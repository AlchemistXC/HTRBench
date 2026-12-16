"""Headless output. SVG coordinates and numeric CSV use the same analysis snapshot."""

from html import escape
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .logger import write_csv
from .model import check
from .physics import TEMPS, compare


def chart(series, xlabel, ylabel, w=800, h=330, equal=False, scatter=0):
    if not series:
        return ""
    low = np.min([np.min(p, axis=0) for _, _, p in series], axis=0)
    high = np.max([np.max(p, axis=0) for _, _, p in series], axis=0)
    if not equal:
        low[1] = min(0, low[1])
    span = np.maximum(high - low, 1e-7)
    view = np.array([w - 110, h - 114])
    if equal:
        extent = view * (span / view).max()
        low = low - (extent - span) / 2
        span = extent

    def project(p):
        return [70, h - 51] + (np.asarray(p) - low) / span * view * [1, -1]

    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
        f'<rect width="{w}" height="{h}" fill="white"/>',
        '<g font-family="Yu Gothic UI, sans-serif" font-size="14" fill="#425967">',
        f'<text x="10" y="21">{escape(ylabel)}</text><text x="{w / 2}" y="{h - 7}">{escape(xlabel)}</text>',
    ]
    for f in np.linspace(0, 1, 6):
        x, y = project(low + span * f)
        elements.extend(
            [
                f'<path d="M{x},63 V{h - 51} M70,{y} H{w - 40}" stroke="#dde6eb"/>',
                f'<text x="{x}" y="{h - 28}" text-anchor="middle">{low[0] + f * span[0]:.4g}</text>',
                f'<text x="60" y="{y + 4}" text-anchor="end">{low[1] + f * span[1]:.4g}</text>',
            ]
        )
    lines = []
    n = 0
    for title, color, pts in series:
        xy = project(pts)
        lines.append((color, xy))
        values = " ".join(f"{x:.2f},{y:.2f}" for x, y in xy)
        if len(lines) > scatter:
            elements.append(
                f'<polyline points="{values}" fill="none" stroke="{escape(color, quote=True)}" stroke-width="2"/>'
            )
        if len(lines) <= scatter or len(xy) <= 1:
            elements.extend(
                f'<circle cx="{x}" cy="{y}" r="4" fill="{escape(color, quote=True)}"/>'
                for x, y in xy
            )
        if title:
            elements.append(
                f'<text x="{70 + n * 117}" y="45" fill="{escape(color, quote=True)}">{escape(title[:14])}</text>'
            )
            n += 1
    return "".join(elements) + "</g></svg>", lines


def plots(items, roi, results, domain="T"):
    wires = []
    series = []
    for i, (row, temp, log) in zip(items, results, strict=True):
        for j, e in enumerate(i.edges):
            wires.append(
                (i.name if j == 0 else "", i.color if e.hot else "#888888", e.points)
            )
        if domain == "T":
            series.append((i.name, i.color, np.c_[TEMPS, temp]))
        elif log:
            series.append((i.name, i.color, np.c_[log["t"], log["P_ROI_W"]]))
    points = roi.outline()
    wires.append(("ROI", "#c47713", np.vstack([points, points[0]])))
    return chart(wires, "X (mm)", "Y (mm)", 640, 560, True), chart(
        series, "T (°C)" if domain == "T" else "t (s)", "P_ROI (W)"
    )


def raster(lines, view, size, path):
    im = Image.new("RGB", size, "white")
    painter = ImageDraw.Draw(im)
    factor = min(np.divide(size, view))
    for color, xy in lines:
        painter.line(
            [
                tuple(pt)
                for pt in (xy - view / np.float64(2)) * factor + np.array(size) / 2
            ],
            fill=color,
            width=4,
        )
    im.save(path)


def export(project, folder, roi=None):
    folder = Path(folder)
    roi = roi or project.roi
    items = [i for i in project.items if i.selected]
    res = compare(project, roi)
    rows = [r[0] for r in res]
    folder.mkdir(parents=True, exist_ok=True)
    write_csv(folder / "HTR_comparison.csv", rows)
    geo, curve = plots(items, roi, res)
    raster(geo[1], (640, 560), (1200, 1200), folder / "HTR_overlay.png")
    raster(curve[1], (800, 330), (1600, 900), folder / "P_ROI_vs_T.png")
    labels = "".join(f"<th>{escape(k)}</th>" for k in rows[0])
    values = "".join(
        "<tr>"
        + "".join(
            f"<td>{escape(str(v)) if v is not None else '—'}</td>" for v in row.values()
        )
        + "</tr>"
        for row in rows
    )
    desc = "".join(
        f"<li>{escape(i.name)} / {escape(i.cal.method)} / {i.cal.scale:g} px/mm / "
        f"{'参照未測定' if i.cal.error is None else str(i.cal.error) + '%'} / "
        f"{escape(r[2]['source']) if r[2] else '記録なし'}</li>"
        for i, r in zip(items, res)
    )
    title = escape(project.name)
    html = f"""<!doctype html><meta charset="utf-8"><title>{title}</title>
    <style>body{{font:15px system-ui;color:#16384a;margin:4%}}svg{{max-width:100%;height:auto}}
    section{{display:flex;align-items:center}}section div{{width:50%}}article{{overflow:auto}}
    td,th{{padding:9px;white-space:nowrap;border-bottom:1px solid #ddd}}th{{background:#153e50;color:white}}</style>
    <h1>{title} ｜ HTRBench</h1><p>{project.mode} · {project.reference} W · 終了 {project.end or "共通範囲"} s</p>
    <p>{escape(roi.name)} · {roi.shape} · {roi.center[0]:g}, {roi.center[1]:g} mm · {roi.size[0]:g} × {roi.size[1]:g} mm · {roi.angle:g}°</p>
    <ul>{desc}</ul><section><div>{geo[0]}</div><div>{curve[0]}</div></section>
    <p>P_ROI は局所発生電熱、P_diffused は表面拡散の推定値、Q_Cu は温度記録と校正値から求めた銅板吸熱率。未測定は — 。</p>
    <article><table><tr>{labels}</tr>{values}</table></article>"""
    (folder / "HTR_report.html").write_text(html, encoding="utf-8")
    return rows


def batch(project, rois, folder):
    check(len(rois) > 0, "ROI が必要です")
    rows = []
    for k, q in enumerate(rois, 1):
        for row in export(project, Path(folder) / f"roi_{k:03}", q):
            rows.append(dict(ROI=q.name, **row))
    write_csv(Path(folder) / "HTR_batch_summary.csv", rows)
    return rows
