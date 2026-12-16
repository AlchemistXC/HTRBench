"""Reproducible training fixture. Generated temperatures are not field evidence."""

import csv
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw

from . import logger, storage, trial
from .model import Calibration, Edge, Item, Project


def generate(folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    cal = Calibration(4, (500, 600), method="synthetic")
    axes = [[(x, y), (x, y * 5 / 12)] for y in (120, -120) for x in (-60, 0, 60)]
    pitch = 12.0
    item = Item("TP 研修用・合成データ", cal=cal)
    img = Image.new("L", (1000, 1200))
    draw = ImageDraw.Draw(img)
    for sign in (1, -1):
        pts = []
        for n, x in enumerate(np.arange(-84, 85, 12)):
            y0, y1 = (114, 56) if n % 2 == 0 else (56, 114)
            pts.extend([[x, sign * y0], [x, sign * y1]])
            if x < 84:
                a = np.linspace(np.pi, 0, 24)[1:-1]
                pts.extend(
                    np.c_[
                        x + 6 + 6 * np.cos(a),
                        sign * (y1 + np.sign(y1 - 85) * 6 * np.sin(a)),
                    ]
                )
        item.edges.append(Edge(pts))
        draw.line(list(map(tuple, cal.px(pts) - 1)), fill=255, width=4)
    item.wire = np.array(img) > 0
    item.cold = np.zeros_like(item.wire)
    item.counts = (4, 0, 2)
    item.carrier = item.raw_mask = np.ones_like(item.wire)
    item.image = item.raw = np.repeat(
        np.where(item.wire, 55, 224).astype("uint8")[:, :, None], 3, axis=2
    )
    item.plans = {
        "axes": axes,
        "pitch": pitch,
        "insets": [23, 23],
        "alternative": False,
        "assigned": "TP00",
        "plates": trial.planned(trial.schedule()[0], axes, pitch),
        "locked": [],
        "origin": [0, 0],
        "templates": {},
        "marks": [],
        "dimensions": [],
        "checks": {"margin": 1.0, "angle_error": 0.0, "halo": 15.0, "forbidden": []},
    }
    from copy import deepcopy

    item.plans["targets"] = deepcopy(item.plans["plates"])
    initial = deepcopy(item.plans)
    project = Project([item], name="TP training")
    storage.save(project, folder / "before.htr")
    rng = np.random.default_rng(713)
    for j, row in enumerate(trial.schedule()):
        plates = trial.planned(row, axes, pitch)
        item.plans.update(assigned=row["run_id"], targets=plates, plates=plates)
        positions = trial.placement(item, plates)
        t = np.arange(-5.0, 101.0)
        u = np.maximum(t, 0)
        tw = 20 + np.minimum(u, 80) * (1.02 + j * 0.0001) - np.maximum(u - 80, 0)
        signals = {
            "time_s": t,
            "T_wire_C": tw,
            "Voltage_V": np.where((t >= 0) & (t < 80), 13.5, 0),
        }
        for pos in positions:
            k = row[pos["slot"]].split("_")[0]
            amplitude = (
                1
                + 0.11 * pos["L_in_mm"]
                + 0.02 * pos["L_halo_mm"]
                + 0.003 * pos["edge_mm"]
            )
            signals[k] = (
                20 + amplitude * (1 - np.exp(-u / 35)) + rng.normal(0, 0.035, len(t))
            )
        source = folder / (row["run_id"] + ".csv")
        with source.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(signals.keys())
            writer.writerows(zip(*signals.values(), strict=True))
        headers, values = logger.read_csv(source)
        mapping = logger.suggest(headers)
        trial.freeze(
            item,
            row,
            plates,
            logger.convert(headers, values, mapping, True),
            source,
            mapping,
            {
                "start": 0,
                "off": 80,
                "common": 60,
                "baseline": 5,
                "post": 20,
                "drive": "DC",
            },
            {"assembly": "SYNTHETIC", "comment": "合成データ・実測ではありません"},
        )
    item.plans = initial
    trial.export_trials(item, folder / "results")
    storage.save(project, folder / "after.htr")
    return project


def training():
    with TemporaryDirectory() as folder:
        return generate(folder)


if __name__ == "__main__":
    import sys

    generate(Path(sys.argv[1]))
