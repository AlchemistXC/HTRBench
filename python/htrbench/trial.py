"""Six simultaneous observations belong to ONE heating run."""

import csv
import hashlib
import itertools
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import cv2 as cv
import numpy as np
import shapely as sh

from .geometry import Wires
from .logger import SENSORS, convert, parse_csv, suggest, write_csv
from .model import ROI, SLOTS, check


def instruments(entries):
    check(set(entries) <= set(SENSORS), "銅板番号を確認してください")
    allowed = {
        "mass_g",
        "thickness_mm",
        "probe_id",
        "flux_id",
        "flux_direction",
        "fixture",
    }
    result = {}
    for key, values in entries.items():
        check(set(values) <= allowed, "台帳の項目を確認してください")
        record = {field: v for field, v in values.items() if v not in (None, "")}
        for field in ("mass_g", "thickness_mm"):
            if field in record:
                record[field] = float(record[field])
                check(
                    np.isfinite(record[field]) and record[field] > 0,
                    "質量・厚さは正値です",
                )
        result[key] = record
    for field in ("probe_id", "flux_id"):
        ids = [r[field] for r in result.values() if field in r]
        check(len(set(ids)) == len(ids), "同一センサーを複数の銅板に割り当てられません")
    return result


def schedule(path=None):
    path = Path(path) if path else Path(__file__).with_name("TP_16_candidate.csv")
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    check(rows and len({r["run_id"] for r in rows}) == len(rows), "重複した通電 ID")
    for row in rows:
        check(
            row["round"].isdigit() and row["layout"] and row["run_id"].strip(),
            "通電表の輪次・ID を確認してください",
        )
        names = []
        for slot in SLOTS:
            key, code = row[slot].split("_")
            check(
                code in ("O", "I", "M", "X", "G10", "G22", "G34"),
                "条件を確認してください",
            )
            names.append(key)
        check(sorted(names) == SENSORS, "板番号を確認してください")
    return rows


def support(item):
    h, w = item.image.shape[:2]
    if item.carrier is None:
        return sh.Polygon(item.cal.mm([[1, 1], [w, 1], [w, h], [1, h]]))
    contours, hierarchy = cv.findContours(
        item.carrier.astype("uint8"), cv.RETR_CCOMP, cv.CHAIN_APPROX_SIMPLE
    )
    check(hierarchy is not None, "有効な載体範囲がありません")
    shapes = []
    for j, c in enumerate(contours):
        if len(c) < 3 or hierarchy[0, j, 3] != -1:
            continue
        holes = [
            item.cal.mm(h[:, 0] + 1)
            for k, h in enumerate(contours)
            if len(h) >= 3 and hierarchy[0, k, 3] == j
        ]
        shapes.append(sh.Polygon(item.cal.mm(c[:, 0] + 1), holes).buffer(0))
    return sh.union_all(shapes)


def plates_default(item):
    check(item.image is not None and item.cal.method, "先に校正してください")
    h, w = item.image.shape[:2]
    return [
        ROI(
            slot,
            tuple(
                item.cal.mm(
                    [(0.18 + 0.32 * (j % 3)) * w, (0.25 if j < 3 else 0.75) * h]
                )
            ),
        )
        for j, slot in enumerate(SLOTS)
    ]


def placement(
    item,
    plates,
    margin=2,
    angle_error=0,
    halo=15,
    forbidden=(),
    light=False,
    boundary=None,
):
    check(
        margin >= 0 and angle_error >= 0 and halo > 0, "誤差・周辺幅を確認してください"
    )
    check(1 <= len(plates) <= 6 and item.cal.method, "校正と銅板が必要です")
    boundary = support(item) if boundary is None else boundary
    carrier = boundary
    if len(forbidden):
        boundary = boundary.difference(sh.union_all([sh.Polygon(x) for x in forbidden]))
    shapes = [sh.Polygon(q.outline()) for q in plates]
    # Conservative swept envelope. Translation is a box, rotation bounded by corner travel.
    envelopes = []
    for q, poly in zip(plates, shapes):
        corners = np.asarray(q.outline())
        swept = sh.MultiPoint(
            np.vstack(
                [
                    corners + [x, y]
                    for x, y in itertools.product((-margin, margin), repeat=2)
                ]
            )
        ).convex_hull
        rotation_bound = (
            np.linalg.norm(corners - q.center, axis=1).max()
            * 2
            * np.sin(np.deg2rad(min(angle_error, 180)) / 2)
        )
        if rotation_bound > 0:
            swept = swept.buffer(rotation_bound, join_style="mitre")
        envelopes.append(swept)
    w = Wires(item) if not item.dirty and any(e.hot for e in item.edges) else None
    rows = []
    for i, (q, poly) in enumerate(zip(plates, shapes)):
        rest = sh.union_all(shapes[:i] + shapes[i + 1 :])
        gap = poly.distance(rest) if len(plates) > 1 else None
        row = {
            "slot": q.name,
            "X_mm": q.center[0],
            "Y_mm": q.center[1],
            "angle_deg": q.angle,
            "area_mm2": poly.area,
            "gap_mm": gap,
            "overlap_mm2": poly.intersection(rest).area,
            "outside_mm2": poly.difference(boundary).area,
            "edge_mm": poly.distance(carrier.boundary),
            "clearance_mm": poly.distance(boundary.boundary),
            "carrier_outside_mm2": poly.difference(carrier).area,
            "support_source": "carrier"
            if item.carrier is not None
            else "image bounds only",
        }
        axes = item.plans.get("axes")
        if axes and q.name in SLOTS:
            a, b = np.array(axes[SLOTS.index(q.name)])
            span = np.linalg.norm(b - a)
            if span:
                d = (b - a) / span
                row["outer_inset_mm"] = np.dot(q.center - a, d)
                row["inner_inset_mm"] = np.dot(b - q.center, d)
                row["transverse_mm"] = np.dot(q.center - a, [-d[1], d[0]])
        if w:
            row["L_in_mm"] = w.clip(q).sum()
        if not light:
            lengths = []
            unsafe = False
            for x, y, a in itertools.product(
                sorted({-margin, 0, margin}),
                sorted({-margin, 0, margin}),
                sorted({-angle_error, 0, angle_error}),
            ):
                moved = replace(
                    q, center=np.add(q.center, [x, y]).tolist(), angle=q.angle + a
                )
                geom = sh.Polygon(moved.outline())
                unsafe |= not boundary.covers(geom) or geom.intersects(rest)
                if w:
                    lengths.append(w.clip(moved).sum())
            sweep = envelopes[i]
            row["risk"] = (
                unsafe
                or not boundary.covers(sweep)
                or any(sweep.intersects(g) for j, g in enumerate(envelopes) if j != i)
            )
            if w:
                row.update(
                    L_min_mm=min(lengths),
                    L_max_mm=max(lengths),
                    L_halo_mm=max(0.0, w.surrounding(q, halo)),
                    entries=w.clip(q, True)[1],
                    Z=not sh.intersects(w.segments, sweep).any(),
                )
        rows.append(row)
    return rows


def planned(row, axes, pitch, outer=23, inner=23, alternative=False, grid=(10, 22, 34)):
    """Use six independent pairs of outer and inner tangent points in mm."""
    check(
        len(axes) == 6 and pitch > 0 and len(grid) == 3,
        "上下各列の外端と内端を指定してください",
    )
    plates = []
    for j, slot in enumerate(SLOTS):
        code = row[slot].split("_")[1]
        a, b = np.asarray(axes[j], float)
        delta = b - a
        span = np.linalg.norm(delta)
        check(span > 0, "同一の基準点です")
        d = delta / span
        x = np.array([-d[1], d[0]]) * (1 if j < 3 else -1)
        oi = np.broadcast_to(np.asarray(outer, float), (6,))[j]
        ii = np.broadcast_to(np.asarray(inner, float), (6,))[j]
        values = {
            "M": (a + b) / 2,
            "X": b - d * 2 if alternative else (a + b) / 2 - x * pitch / 2,
            "O": a + d * oi,
            "I": b - d * ii,
        }
        values.update({k: b + d * dist for k, dist in zip(("G10", "G22", "G34"), grid)})
        check(code in values, "不明な条件 " + code)
        plates.append(
            ROI(
                slot,
                tuple(values[code]),
                angle=float(np.degrees(np.arctan2(x[1], x[0]))),
            )
        )
    return plates


def recommend(item, axes, margin=2, offsets=range(14, 30)):
    """Screen supported locations by minimax mismatch to each centre's actual L."""
    w = Wires(item)
    allowed = support(item)
    out = []
    for name in SLOTS:

        def board(code, dist, name=name):
            r = {s: "_M" for s in SLOTS}
            r[name] = "_" + code
            return planned(r, axes, 1, dist, dist)[SLOTS.index(name)]

        target = w.clip(board("M", 0)).sum()
        record = {"slot": name, "M_mm": target}
        for code in ("O", "I"):
            candidates = []
            for d in offsets:
                q = board(code, d)
                if not allowed.covers(
                    sh.Polygon(q.outline()).buffer(margin * np.sqrt(2))
                ):
                    continue
                values = [
                    w.clip(replace(q, center=np.add(q.center, [x, y]))).sum()
                    for x, y in itertools.product([-margin, 0, margin], repeat=2)
                ]
                candidates.append((max(abs(np.array(values) - target)), d))
            if candidates:
                record[code + "_max_error"], record[code + "_mm"] = min(candidates)
        out.append(record)
    return out


def sample(t, y, when):
    if when is None or when < t[0] or when > t[-1]:
        return None
    v = np.interp(when, t, y)
    return float(v) if np.isfinite(v) else None


def analyse(
    log,
    start,
    off,
    common,
    baseline=5,
    post=0,
    drive="unknown",
    meter_wh=None,
    verified_rt=None,
):
    check(
        "Tw" in log
        and "t" in log
        and len(log["t"]) >= 2
        and all(np.shape(y) == np.shape(log["t"]) for y in log.values()),
        "同期エラー。各列の時刻とサンプル数を確認してください",
    )
    t = log["t"] - start
    stop = off - start
    check(
        0 < stop <= t[-1] + 1e-9
        and common > 0
        and baseline > 0
        and post >= 0
        and np.all(np.diff(t) > 0),
        "通電・評価時間を確認してください",
    )
    pre = (t >= -baseline) & (t < 0)
    check(pre.any() and t[0] <= -baseline, "通電前の基準区間全体が必要です")
    tw = log["Tw"]
    check(
        np.isfinite(tw).all() and sample(t, tw, 0) < 100,
        "通電開始時の線温を確認してください",
    )
    cross = np.flatnonzero((t[1:] > 0) & (tw[:-1] < 100) & (tw[1:] >= 100))
    event = None
    if len(cross):
        j = cross[0]
        v = t[j] + (100 - tw[j]) * (t[j + 1] - t[j]) / (tw[j + 1] - tw[j])
        if v <= stop + 1e-8:
            event = float(v)
    result = {
        "t100_s": event,
        "off_s": stop,
        "common_s": common,
        "drive": drive,
        "power_source": "missing",
        "E_HTR_J": None,
        "sample_count": len(t),
        "baseline_count": int(pre.sum()),
        "wire_event": "reached" if event is not None else "not reached",
        "formula_version": "TP-1",
    }
    active = (t > 0) & (t < stop)

    def window(y):
        return np.r_[np.interp(0, t, y), y[active], np.interp(stop, t, y)]

    if "V" in log:
        v = window(log["V"])
        good = v[np.isfinite(v)]
        result.update(
            V_min=good.min() if len(good) else None,
            V_max=good.max() if len(good) else None,
        )
    if meter_wh is not None:
        first, last = meter_wh
        check(
            np.isfinite(meter_wh).all() and last >= first,
            "積算電力量を確認してください",
        )
        result.update(E_HTR_J=(last - first) * 3600, power_source="manual Wh")
    elif "Wh" in log:
        first, last = sample(t, log["Wh"], 0), sample(t, log["Wh"], stop)
        if first is not None and last is not None and last >= first:
            result.update(E_HTR_J=(last - first) * 3600, power_source="meter Wh")
    if result["E_HTR_J"] is None:
        p = log.get("Power")
        if (
            p is None
            and drive in ("DC", "synchronous VI")
            and "V" in log
            and "I" in log
        ):
            p = log["V"] * log["I"]
        if p is not None and np.isfinite(window(p)).all():
            result.update(
                E_HTR_J=np.trapezoid(window(p), window(t)),
                power_source="meter W" if "Power" in log else drive,
            )
    if verified_rt is not None:
        from .physics import resistance

        check(
            drive == "DC"
            and "V" in log
            and np.isfinite(window(log["V"])).all()
            and verified_rt.mode == "table"
            and verified_rt.duty == 1,
            "直流・電圧記録・校正済み R(T) 表が必要です",
        )
        temps = window(tw)
        check(
            temps.min() >= verified_rt.temperatures[0]
            and temps.max() <= verified_rt.temperatures[-1],
            "R(T) 表の温度範囲外です",
        )
        result.update(
            E_HTR_est_J=np.trapezoid(
                window(log["V"]) ** 2 / resistance(verified_rt, temps), window(t)
            ),
            estimate_source="DC / verified R(T)",
        )
    observations = {}
    for plate in SENSORS:
        y = log.get(plate)
        if y is None or not np.isfinite(y[pre]).all():
            observations[plate] = {
                "status": "missing",
                "dT_common_C": None,
                "dT_100_C": None,
            }
            continue
        base = float(y[pre].mean())
        rise = y - base
        values = {
            "T0_C": base,
            "dT_common_C": sample(t, rise, common) if common <= stop else None,
            "dT_100_C": sample(t, rise, event),
            "dT_off_C": sample(t, rise, stop),
            "valid_samples": int(np.isfinite(y).sum()),
        }
        values["status"] = (
            "ok" if values["dT_common_C"] is not None else "missing common"
        )
        if post > 0 and t[-1] >= stop + post:
            part = (t > stop) & (t < stop + post)
            tt = np.r_[stop, t[part], stop + post]
            yy = np.interp(tt, t, rise)
            if np.isfinite(yy).all():
                k = np.argmax(yy)
                values.update(peak_C=yy[k], delay_s=tt[k] - stop)
        flux = log.get("Flux" + str(int(plate[1:])))
        if flux is not None:
            values["flux_W_m2"] = sample(t, flux, common) if common <= stop else None
        observations[plate] = values
    return result, observations


def freeze(item, row, plates, log, source, mapping, settings, meta=None):
    run = row["run_id"]
    raw = Path(source).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    check(
        run not in item.trials
        and all(v["sha256"] != digest for v in item.trials.values()),
        "通電 ID または CSV が登録済みです",
    )
    check(
        [p.name for p in plates] == list(SLOTS)
        and all(p.shape == "rect" and np.allclose(p.size, [40, 40]) for p in plates),
        "U1～L3 の 40 mm 銅板を 6 枚配置してください",
    )
    check(sorted(row[s].split("_")[0] for s in SLOTS) == SENSORS, "板番号の重複")
    check(not item.dirty, "配線を再解析してから登録してください")
    headers, values = parse_csv(raw)
    mapping = mapping or suggest(headers)
    confirmed = convert(headers, values, mapping, True)
    check(
        confirmed.keys() == log.keys()
        and all(np.array_equal(confirmed[k], log[k], equal_nan=True) for k in log),
        "CSV がプレビュー後に変更されました。再度読み込んでください",
    )
    sync = (meta or {}).get("sync", "single")
    check(
        sync == "single"
        or (
            sync == "verified"
            and meta.get("sync_event", "").strip()
            and np.isfinite(meta.get("applied_offset_s", 0))
        ),
        "同期未確認。時刻合わせを確認してください",
    )
    devices = instruments(item.instruments)
    alternative = item.plans.get("alternative", False)
    if row["layout"] != "M0":
        check(
            all(
                r.get("alternative", False) == alternative
                for r in item.trials.values()
                if r["schedule"]["layout"] != "M0"
            ),
            "正式試験中は X と G−2 の切替ができません",
        )
    info, obs = analyse(log, **settings)
    rows = placement(item, plates, **item.plans.get("checks", {}))
    check(
        all(r["overlap_mm2"] < 1e-8 and r["outside_mm2"] < 1e-8 for r in rows),
        "銅板が重複または載体から外れています",
    )
    targets = (
        {q.name: q for q in item.plans.get("targets", [])}
        if item.plans.get("assigned") == run
        else {}
    )
    for location in rows:
        plate, condition = row[location["slot"]].split("_")
        if condition == "X" and item.plans.get("alternative"):
            condition = "G-2"
        location.update(obs[plate], plate=plate, condition=condition)
        channel = "Flux" + str(int(plate[1:]))
        location.update(
            temperature_channel=mapping.get(plate, [None])[0],
            flux_channel=mapping.get(channel, [None])[0],
        )
        location.update(devices.get(plate, {}))
        target = targets.get(location["slot"])
        if target:
            location.update(
                target_X_mm=target.center[0],
                target_Y_mm=target.center[1],
                target_angle_deg=target.angle,
                delta_X_mm=location["X_mm"] - target.center[0],
                delta_Y_mm=location["Y_mm"] - target.center[1],
                delta_angle_deg=(location["angle_deg"] - target.angle + 180) % 360
                - 180,
            )
    metadata = {"actual_order": len(item.trials) + 1, **(meta or {})}
    record = {
        "item_id": item.id,
        "revision": item.revision,
        "cal": item.cal,
        "circuit": item.circuit,
        "plates": plates,
        "meta": metadata,
        "alternative": alternative,
        "dimensions": item.plans.get("dimensions", []),
        "axes": item.plans.get("axes", []),
        "chain": item.plans.get("chain", False),
        "checks": item.plans.get("checks", {}),
        "marks": item.plans.get("marks", []),
        "origin": item.plans.get("origin", [0, 0]),
        "schedule": row,
        "settings": settings,
        "source": Path(source).name,
        "sha256": digest,
        "raw_csv": np.frombuffer(raw, dtype=np.uint8),
        "mapping": mapping,
        "log": log,
        "summary": info,
        "rows": rows,
    }
    item.capture_frame()
    item.trials[run] = deepcopy(record)
    return record


def paired(trials, metric="dT_common_C"):
    lookup = {}
    for rec in trials.values():
        r = rec["schedule"]
        if r["analysis_status"] == "exclude" or r["layout"] == "M0":
            continue
        cfg = rec["settings"]
        group = (
            rec["meta"].get("assembly", ""),
            rec["revision"],
            r["round"],
            cfg["common"],
            cfg.get("baseline", 5),
        )
        for j in range(3):
            u, l = rec["rows"][j], rec["rows"][j + 3]
            if None in (u[metric], l[metric]):
                continue
            lookup.setdefault((*group, j + 1), {})[(u["condition"], l["condition"])] = (
                u[metric] - l[metric]
            )
    output = []
    for (assembly, rev, r, t, base, col), dif in lookup.items():
        for a, b in [("O", "I"), ("X", "M"), ("G-2", "M")]:
            if (a, b) in dif and (b, a) in dif:
                output.append(
                    {
                        "assembly": assembly,
                        "revision": rev,
                        "round": r,
                        "common_s": t,
                        "baseline": base,
                        "column": col,
                        "contrast": a + "-" + b,
                        "delta_C": (dif[a, b] - dif[b, a]) / 2,
                        "metric": metric,
                    }
                )
    return output


def export_trials(item, folder, logger_dir=None):
    import json

    from .audit import verify
    from .study import export_summary

    folder = Path(folder)
    check(
        logger_dir is None or folder.resolve() != Path(logger_dir).resolve(),
        "CSV 原本と出力先は別のフォルダーを指定してください",
    )
    checks = verify(item, logger_dir)
    folder.mkdir(exist_ok=True, parents=True)
    runs, obs, series = [], [], []
    for run, rec in item.trials.items():
        from dataclasses import asdict

        settings = rec["settings"].copy()
        if settings.get("verified_rt") is not None:
            settings["verified_rt"] = json.dumps(asdict(settings["verified_rt"]))
        runs.append(
            rec["schedule"]
            | rec["meta"]
            | settings
            | {
                "source": rec["source"],
                "sha256": rec["sha256"],
                "alternative": rec.get("alternative", False),
                "sample": item.frame(rec).name,
                "item_id": rec["item_id"],
                "scale_px_mm": rec["cal"].scale,
                "calibration": rec["cal"].method,
                "cal_error_pct": rec["cal"].error,
                "mapping": json.dumps(rec["mapping"], ensure_ascii=False),
                "review_history": json.dumps(
                    rec.get("reviews", []), ensure_ascii=False
                ),
                "revision": rec["revision"],
            }
            | rec["summary"]
        )
        obs.extend(dict(run_id=run, **r) for r in rec["rows"])
        log = rec["log"]
        raw_times = None
        if "raw_csv" in rec:
            headers, values = parse_csv(rec["raw_csv"].tobytes())
            idx = headers.index(rec["mapping"]["t"][0])
            raw_times = [v[idx] for v in values]
        for j in range(len(log["t"])):
            t = log["t"][j]
            data = {
                "run_id": run,
                "t_relative_s": t - rec["settings"]["start"],
                "original_time": raw_times[j] if raw_times else None,
                **{k: v[j] if np.isfinite(v[j]) else None for k, v in log.items()},
            }
            if (
                rec["summary"]["drive"] == "DC"
                and data.get("V") is not None
                and data.get("I") is not None
            ):
                data["spot_W"] = data["V"] * data["I"]
            series.append(data)
    pairs = paired(item.trials) + paired(item.trials, "dT_100_C")
    for name, rows in [
        ("runs", runs),
        ("plates", obs),
        ("times", series),
        ("paired", pairs),
        ("verification", checks),
    ]:
        write_csv(folder / (name + ".csv"), rows)
    export_summary(item, folder, pairs, checks)
    return checks
