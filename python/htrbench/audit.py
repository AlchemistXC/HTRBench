"""Checks from archived or original logger rows, independent of the TP evaluator."""

import hashlib
from bisect import bisect_left
from copy import deepcopy
from math import fsum, isclose, isfinite
from pathlib import Path
from uuid import uuid4

import numpy as np
import shapely as sh

from .logger import convert, parse_csv, suggest
from .model import check
from .trial import analyse


def replay(record, folder=None):
    """Permit pre-archive projects to be verified against a supplied directory."""
    if folder is not None:
        path = Path(folder).resolve()
        file = (path / record["source"]).resolve()
        check(file.parent == path, "ファイル名を確認してください")
        data = file.read_bytes()
    else:
        check("raw_csv" in record, "原本が未収録です。CSV フォルダーを指定してください")
        data = record["raw_csv"].tobytes()
    check(
        hashlib.sha256(data).hexdigest() == record["sha256"],
        "CSV の SHA-256 が異なります",
    )
    headers, rows = parse_csv(data)
    signals = convert(headers, rows, record["mapping"] or suggest(headers), True)
    check(
        signals.keys() == record["log"].keys()
        and all(
            np.array_equal(v, record["log"][k], equal_nan=True)
            for k, v in signals.items()
        ),
        "時系列または列の割り当てが原本と一致しません",
    )
    return signals


def _at(times, y, when):
    if when is None or not times[0] <= when <= times[-1]:
        return None
    j = bisect_left(times, when)
    if times[j] == when:
        return float(y[j]) if isfinite(y[j]) else None
    a, b = y[j - 1 : j + 1]
    if not isfinite(a) or not isfinite(b):
        return None
    return float(a + (b - a) * ((when - times[j - 1]) / (times[j] - times[j - 1])))


def expected(signals, cfg, plate):
    # Scalar interpolation on original timestamps, separate from trial.analyse.
    t, wire = signals["t"], signals["Tw"]
    t0, off = cfg["start"], cfg["off"]
    target = t0 + cfg["common"]
    hit = None
    for j in range(1, len(t)):
        if wire[j - 1] < 100 <= wire[j]:
            at = t[j - 1] + (t[j] - t[j - 1]) * (
                (100 - wire[j - 1]) / (wire[j] - wire[j - 1])
            )
            if t0 < at <= off + 1e-8:
                hit = at
                break
    vals = {
        "t100_s": None if hit is None else float(hit - t0),
        "dT_common_C": None,
        "dT_100_C": None,
        "dT_off_C": None,
        "T0_C": None,
    }
    if plate not in signals:
        return vals
    y = signals[plate]
    pre = y[bisect_left(t, t0 - cfg.get("baseline", 5)) : bisect_left(t, t0)]
    if len(pre) == 0 or not all(map(isfinite, pre)):
        return vals
    base = fsum(pre) / len(pre)
    vals["T0_C"] = base
    for key, when in [
        ("dT_common_C", target if target <= off else None),
        ("dT_100_C", hit),
        ("dT_off_C", off),
    ]:
        v = _at(t, y, when)
        if v is not None:
            vals[key] = v - base
    return vals


def _same(a, b):
    return (
        (a is b)
        if a is None or b is None
        else isclose(a, b, abs_tol=1e-8, rel_tol=1e-10)
    )


def verify(item, folder=None):
    """Return explicit missing / mismatch states, never equate synthetic data with field validation."""
    output = []
    for run, rec in item.trials.items():
        try:
            signals = replay(rec, folder)
        except (ValueError, KeyError, IndexError, OSError) as exc:
            output.append(
                {
                    "run_id": run,
                    "status": "source error",
                    "detail": str(exc),
                    "basis": "external" if folder else "archive",
                }
            )
            continue
        frame = item.frame(rec)
        edges = (
            [e for e in frame.edges if e.hot]
            if frame.revision == rec["revision"]
            else []
        )
        segments = None
        if edges:
            segments = sh.linestrings(
                np.concatenate(
                    [np.stack([e.points[:-1], e.points[1:]], axis=1) for e in edges]
                )
            )
        for q, row in zip(rec["plates"], rec["rows"], strict=True):
            plate = rec["schedule"][q.name].split("_")[0]
            values = expected(signals, rec["settings"], plate)
            values.update(X_mm=q.center[0], Y_mm=q.center[1], angle_deg=q.angle)
            if segments is not None and row.get("L_in_mm") is not None:
                values["L_in_mm"] = float(
                    sh.length(sh.intersection(segments, sh.Polygon(q.outline()))).sum()
                )
            mismatches = [
                key
                for key, v in values.items()
                if not _same(
                    v, rec["summary"].get(key) if key == "t100_s" else row.get(key)
                )
            ]
            if row["plate"] != plate or row["slot"] != q.name:
                mismatches.append("plate/slot")
            missing = [
                key
                for key in ("dT_common_C", "dT_100_C", "L_in_mm")
                if values.get(key) is None
            ]
            output.append(
                {
                    "run_id": run,
                    "slot": q.name,
                    "plate": plate,
                    "basis": "external" if folder else "archive",
                    "status": "mismatch"
                    if mismatches
                    else "incomplete"
                    if missing
                    else "consistent",
                    "detail": ", ".join(mismatches or missing),
                    "source": rec["source"],
                    "calibration": rec["cal"].method,
                    "revision": rec["revision"],
                    **values,
                }
            )
    return output


def recalculate(item, common, baseline, post):
    """Create a separate analysis series. Preserve source identity, geometry and exclusions."""
    check(item.trials, "測定記録がありません")
    result = deepcopy(item)
    result.name += f" / 再評価 {common:g} s"
    result.id = uuid4().hex
    for frame in result.frames.values():
        frame.id = result.id
    for record in result.trials.values():
        settings = record["settings"]
        record["meta"].update(
            parent_item=item.id,
            previous_common_s=settings["common"],
            previous_baseline_s=settings.get("baseline", 5),
            previous_post_s=settings.get("post", 0),
        )
        settings.update(common=common, baseline=baseline, post=post)
        signals = replay(record) if "raw_csv" in record else record["log"]
        summary, observations = analyse(signals, **settings)
        record.update(summary=summary, item_id=result.id)
        for row in record["rows"]:
            for key in (
                "T0_C",
                "peak_C",
                "delay_s",
                "dT_off_C",
                "flux_W_m2",
                "valid_samples",
            ):
                row.pop(key, None)
            row.update(observations[row["plate"]])
    return result
