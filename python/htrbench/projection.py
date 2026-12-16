"""Reproject measured geometry through the original photo, retaining plate dimensions."""

from copy import deepcopy
from dataclasses import replace

import numpy as np

from .model import check, rotation


def projector(old, new, matrix):
    def points(xy):
        uv = old.px(xy) - 1
        homogeneous = uv @ matrix[:, :2].T + matrix[:, 2]
        z = homogeneous[..., 2:]
        check(
            np.isfinite(homogeneous).all()
            and (np.all(z > 1e-10) or np.all(z < -1e-10)),
            "再投影できない点があります。基準点を確認してください",
        )
        return new.mm(homogeneous[..., :2] / z + 1)

    return points


def move_roi(q, points):
    # A real board stays the same physical size even when the image scale changes.
    center = points(q.center)
    dx = points(q.center + rotation(q.angle)[:, 0]) - center
    check(np.linalg.norm(dx) > 1e-10, "銅板の向きが不明です")
    return replace(
        q, center=tuple(center), angle=float(np.rad2deg(np.arctan2(dx[1], dx[0])))
    )


def transfer(item, new, matrix):
    points = projector(item.cal, new, matrix)
    edges = [replace(e, points=points(e.points)) for e in item.edges]
    plans = deepcopy(item.plans)
    for p in [plans, *plans.get("templates", {}).values()]:
        if not p:
            continue
        p.pop("assigned", None)
        p.pop("targets", None)
        p["plates"] = [move_roi(q, points) for q in p["plates"]]
        for key in ("origin", "marks", "axes"):
            if key in p and len(p[key]):
                p[key] = points(p[key]).tolist()
        checks = p["checks"]
        checks["forbidden"] = [
            points(boundary).tolist() for boundary in checks.get("forbidden", [])
        ]
        for dim in p["dimensions"]:
            for name in ("a", "b"):
                anchor = dim[name]
                if anchor["index"] == -1:
                    anchor["point"] = points(anchor["point"]).tolist()
            if "text" in dim:
                dim["text"] = points(dim["text"]).tolist()
            axis = int(dim["axis"] == "X")
            dim["offset"] = float(points(np.eye(2)[axis] * dim["offset"])[axis])
    return edges, plans
