"""Blocked trial summaries. Effects describe associations within a single mounting."""

from collections import defaultdict
from html import escape
from pathlib import Path

import numpy as np

from .logger import write_csv
from .reports import chart


def grid_rows(trials):
    rows = []
    for name, rec in trials.items():
        s = rec["schedule"]
        if s["analysis_status"] == "exclude" or s["layout"] == "M0":
            continue
        for r in rec["rows"]:
            if r["condition"].startswith("G"):
                d = r.get("inner_inset_mm")
                rows.append(
                    dict(
                        run_id=name,
                        assembly=rec["meta"].get("assembly", ""),
                        revision=rec["revision"],
                        common_s=rec["settings"]["common"],
                        baseline=rec["settings"].get("baseline", 5),
                        offset_mm=-d if d is not None else None,
                        **r,
                    )
                )
    return rows


def grid_plot(rows):
    groups = {
        (r["assembly"], r["revision"], r["common_s"], r["baseline"]) for r in rows
    }
    if len(groups) != 1:
        return None
    pts = defaultdict(list)
    for r in rows:
        if r["offset_mm"] is not None and r["dT_common_C"] is not None:
            pts[r["condition"]].append([r["offset_mm"], r["dT_common_C"]])
    if not pts:
        return None
    scatter = np.vstack(list(pts.values()))
    means = sorted(np.mean(v, axis=0).tolist() for v in pts.values())
    return chart(
        [("ΔT", "#406287", scatter), ("平均", "#b25718", np.array(means))],
        "mm",
        "ΔT   /   °C",
        scatter=1,
    )


def contrast_summary(pairs):
    groups = defaultdict(lambda: defaultdict(list))
    for p in pairs:
        key = tuple(
            p[k]
            for k in [
                "assembly",
                "revision",
                "common_s",
                "baseline",
                "contrast",
                "metric",
            ]
        )
        groups[key][p["round"]].append(p["delta_C"])
    rows = []
    for (assembly, rev, t, b, contrast, metric), rounds in groups.items():
        means = [np.mean(values) for values in rounds.values() if len(values) == 3]
        rows.append(
            {
                "assembly": assembly,
                "revision": rev,
                "common_s": t,
                "baseline": b,
                "contrast": contrast,
                "metric": metric,
                "complete_rounds": len(means),
                "paired_columns": sum(map(len, rounds.values())),
                "mean_C": np.mean(means) if means else None,
                "sd_C": np.std(means, ddof=1) if len(means) > 1 else None,
            }
        )
    return rows


def effects_plot(pairs):
    rows = [p for p in pairs if p["metric"] == "dT_common_C"]
    if not rows:
        return None
    keys = sorted({p["contrast"] for p in rows})
    series = []
    for k, color in zip(keys, ["#08746b", "#c25821", "#2065ac"]):
        pts = sorted(
            [(int(p["round"]) - 1) * 3 + p["column"], p["delta_C"]]
            for p in rows
            if p["contrast"] == k
        )
        series.append((k, color, np.asarray(pts)))
    return chart(series, "(round - 1) × 3 + column", "ΔT   /   °C")


def associations(trials):
    """Fixed run, slot and plate effects. Validate rank and held-run contrasts before publishing."""
    groups = defaultdict(list)
    for name, rec in trials.items():
        s = rec["schedule"]
        if s["analysis_status"] == "exclude" or s["layout"] == "M0":
            continue
        cfg = rec["settings"]
        key = (
            rec["meta"].get("assembly", ""),
            rec["revision"],
            cfg["common"],
            cfg.get("baseline", 5),
            rec.get("checks", {}).get("halo", 15),
        )
        groups[key].extend(
            dict(r, run=name)
            for r in rec["rows"]
            if r.get("dT_common_C") is not None
            and "L_in_mm" in r
            and r.get("support_source") == "carrier"
        )
    results = []
    for (assembly, rev, t, b, halo), rows in groups.items():
        info = {
            "assembly": assembly,
            "revision": rev,
            "common_s": t,
            "baseline": b,
            "halo_mm": halo,
            "n": len(rows),
        }
        results.append(info)
        names = sorted({r["run"] for r in rows})
        info["runs"] = len(names)
        if len(names) < 6:
            info["status"] = "insufficient runs"
            continue
        # Predictor order and scaling are fixed before examining response.
        x = np.array([[r["L_in_mm"], r["L_halo_mm"], r["edge_mm"]] for r in rows]) / 10
        y = np.array([r["dT_common_C"] for r in rows])
        slots = np.array(
            [
                [
                    r[k] == v
                    for k in ("slot", "plate")
                    for v in sorted({p[k] for p in rows})
                ]
                for r in rows
            ],
            float,
        )
        ids = np.array([r["run"] for r in rows])

        # Within-run demeaning removes only additive offsets.
        def centered(a, names=names, ids=ids):
            result = a.copy()
            for run in names:
                result[ids == run] -= a[ids == run].mean(axis=0)
            return result

        z = centered(slots)
        x, y = centered(x), centered(y)

        def fit(mask, x=x, y=y, z=z):
            block = z[mask]
            design = np.c_[block, x[mask]]
            residual = x[mask] - block @ np.linalg.lstsq(block, x[mask], rcond=None)[0]
            scales = residual.std(axis=0)
            if (
                np.linalg.matrix_rank(design) - np.linalg.matrix_rank(block) < 3
                or min(scales) < 1e-6
                or np.linalg.cond(residual / scales) > 30
            ):
                return None
            return np.linalg.lstsq(design, y[mask], rcond=None)[0]

        beta = fit(np.ones(len(y), bool))
        if beta is None:
            info["status"] = "insufficient independent variation"
            continue
        errors = []
        for run in names:
            mask = ids != run
            train = fit(mask)
            if train is None:
                break
            errors.extend(y[~mask] - np.c_[z[~mask], x[~mask]] @ train)
        if len(errors) != len(y):
            info["status"] = "unstable across held runs"
            continue
        info.update(
            status="exploratory, within-run only",
            L_in_C_per_10mm=beta[-3],
            L_halo_C_per_10mm=beta[-2],
            edge_C_per_10mm=beta[-1],
            held_run_centered_RMSE_C=np.sqrt(np.mean(np.square(errors))),
        )
    return results


def export_summary(item, folder, pairs, checks):
    folder = Path(folder)
    means = contrast_summary(pairs)
    fits = associations(item.trials)
    grid = grid_rows(item.trials)
    write_csv(folder / "grid.csv", grid)
    write_csv(folder / "repeatability.csv", means)
    write_csv(folder / "association.csv", fits)

    def html_table(rows):
        if not rows:
            return "<p>有効なペアまたは測定記録がありません。</p>"
        keys = list(dict.fromkeys(k for row in rows for k in row))
        header = "".join("<th>" + escape(k) + "</th>" for k in keys)
        body = "".join(
            "<tr>"
            + "".join(
                "<td>" + escape(str(row.get(k))) + "</td>"
                if row.get(k) is not None
                else "<td>—</td>"
                for k in keys
            )
            + "</tr>"
            for row in rows
        )
        return f"<div><table><tr>{header}</tr>{body}</table></div>"

    graphs = []
    for group in sorted(
        {(p["assembly"], p["revision"], p["common_s"], p["baseline"]) for p in pairs}
    ):
        sub = [
            p
            for p in pairs
            if (p["assembly"], p["revision"], p["common_s"], p["baseline"]) == group
        ]
        plot = effects_plot(sub)
        if plot:
            graphs.append(
                f"<h3>{escape(str(group[0]))} · rev {group[1]} · {group[2]} s</h3>"
                + plot[0]
            )
    grid_chart = grid_plot(grid)
    runs = [
        dict(run_id=k, status=r["schedule"]["analysis_status"], **r["summary"])
        for k, r in item.trials.items()
    ]
    failures = sum(r["status"] in ("source error", "mismatch") for r in checks)
    incomplete = sum(r["status"] == "incomplete" for r in checks)
    status = f"照合エラー {failures} 件、欠測を含む照合 {incomplete} 件。詳細は verification.csv を参照してください。"
    if failures:
        status = "要確認。集計値の使用前に原本と測定記録を確認してください。" + status
    report = f"""<!doctype html><meta charset="utf-8"><title>HTRBench TP</title>
    <style>body{{margin:4%;font:15px system-ui;color:#143549}}div{{overflow:auto}}table{{border-collapse:collapse}}
    td,th{{padding:8px;border-bottom:1px solid #ddd;white-space:nowrap}}th{{background:#133549;color:white}}svg{{max-width:100%}}</style>
    <h1>TP 試験　/　{escape(item.name)}</h1>
    <p>{status}</p>
    <p>初回 M0 と除外記録は集計対象外。通電ごとの 6 枚は同時測定です。温度差は °C、電力量は J。</p>
    <h2>ペア差と再現性</h2>{"".join(graphs)}{html_table(means)}
    <p>3 列がそろった輪次のみ平均・標準偏差を計算。欠測は — 。</p>
    <h2>グリッド試験</h2><p>横軸は内端から空白部方向への実距離。点は測定値、線は条件別平均。異なる組付や評価条件は重ねません。</p>
    {grid_chart[0] if grid_chart else "個別記録は grid.csv を参照してください。"}
    <h2>探索的な関連</h2><p>通電内で中心化し、板番号と位置を調整。独立な変動が小さい場合は係数を出力しません。
    係数は因果効果・寄与率ではありません。</p>{html_table(fits)}<h2>通電記録</h2>{html_table(runs)}"""
    (folder / "TP_report.html").write_text(report, encoding="utf-8")
