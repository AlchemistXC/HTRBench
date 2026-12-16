"""Exact ROI clipping with segment order and repeated traversals preserved."""

import itertools

import numpy as np
import shapely as shp

from .model import check, rotation


def intervals(a, b, roi):
    """Intervals in local ROI coordinates. Columns are segment index, t0 and t1."""
    d = b - a
    length2 = np.einsum("ij,ij->i", d, d)
    good = length2 > 1e-20
    if roi.shape == "poly":
        poly = shp.Polygon(roi.vertices)
        pieces, indices = shp.get_parts(
            shp.intersection(shp.linestrings(np.stack([a, b], axis=1)), poly),
            return_index=True,
        )
        result = []
        for piece, j in zip(pieces, indices):
            if not good[j] or piece.length == 0:
                continue
            lo, hi = sorted(
                (np.asarray(piece.coords)[[0, -1]] - a[j]) @ d[j] / length2[j]
            )
            result.append([j, max(0.0, lo), min(hi, 1.0)])
        merged = []
        for j, lo, hi in sorted(result):
            if hi - lo <= 1e-12:
                continue
            if merged and j == merged[-1][0] and lo <= merged[-1][2] + 1e-11:
                merged[-1][2] = max(merged[-1][2], hi)
            else:
                merged.append([j, lo, hi])
        return np.array(merged).reshape(-1, 3)
    if roi.shape == "rect":
        half = np.asarray(roi.size) / 2
        fixed = np.abs(d) < 1e-13
        good &= ~np.any(fixed & (np.abs(a) > half + 1e-12), axis=1)
        safe = np.where(fixed, 1.0, d)
        r1 = (-half - a) / safe
        r2 = (half - a) / safe
        lo = np.where(fixed, 0, np.minimum(r1, r2)).max(axis=1)
        hi = np.where(fixed, 1, np.maximum(r1, r2)).min(axis=1)
    else:
        u = np.einsum("ij,ij->i", d, a)
        det = u * u - length2 * ((a * a).sum(axis=1) - (roi.size[0] / 2) ** 2)
        good &= det > 0
        root = np.sqrt(det.clip(0))
        lo = (-u - root) / np.where(good, length2, 1)
        hi = (-u + root) / np.where(good, length2, 1)
    lo, hi = np.maximum(0, lo), np.minimum(1, hi)
    idx = np.flatnonzero(good & (hi - lo > 1e-12))
    return np.column_stack([idx, lo[idx], hi[idx]])


class Wires:
    def __init__(self, item):
        check(not item.dirty, "配線の再解析が必要です")
        self.edges = [e for e in item.edges if e.hot and e.length > 0]
        check(self.edges, "発熱線を確認してください")
        self.lengths = np.array([e.length for e in self.edges])
        self.branches = np.array([e.branch for e in self.edges])
        self.a = np.vstack([e.points[:-1] for e in self.edges])
        self.b = np.vstack([e.points[1:] for e in self.edges])
        self.idx = np.repeat(
            np.arange(len(self.edges)), [len(e.points) - 1 for e in self.edges]
        )
        self.ds = np.linalg.norm(self.b - self.a, axis=1)
        self.segments = shp.linestrings(np.stack([self.a, self.b], axis=1))

    def clip(self, roi, details=False):
        rot = rotation(roi.angle)
        a = (self.a - roi.center) @ rot
        b = (self.b - roi.center) @ rot
        j, lo, hi = intervals(a, b, roi).T
        j = j.astype(int)
        covered = self.ds[j] * (hi - lo)
        lens = np.bincount(self.idx[j], weights=covered, minlength=len(self.edges))
        if not details:
            return lens
        continuous = (
            (np.diff(j) == 1)
            & (np.diff(self.idx[j]) == 0)
            & (lo[1:] < 1e-11)
            & (hi[:-1] > 1 - 1e-11)
        )
        entries = len(j) - int(continuous.sum())
        d = b - a
        f = np.clip(-(a * d).sum(axis=1) / np.maximum(self.ds**2, 1e-30), 0, 1)
        nearest = np.min(np.linalg.norm(a + f[:, None] * d, axis=1))
        quad = np.zeros((len(lens), 4))
        for n, l, h in zip(j, lo, hi):
            cuts = [l, h]
            for axis in (0, 1):
                if abs(d[n, axis]) > 1e-12:
                    cut = -a[n, axis] / d[n, axis]
                    if l < cut < h:
                        cuts.append(cut)
            cuts.sort()
            for start, stop in itertools.pairwise(cuts):
                m = a[n] + (start + stop) * 0.5 * d[n]
                x, y = np.where(abs(m) < 1e-10, 0.5, m > 0)
                quad[self.idx[n]] += (
                    self.ds[n]
                    * (stop - start)
                    * np.array([x * y, (1 - x) * y, (1 - x) * (1 - y), x * (1 - y)])
                )
        return lens, entries, nearest, quad

    def surrounding(self, roi, radius=15):
        return float(
            shp.length(
                shp.intersection(
                    self.segments, shp.Polygon(roi.outline()).buffer(radius)
                )
            ).sum()
            - self.clip(roi).sum()
        )


def ring(roi, size):
    return roi.resized(
        np.asarray(roi.size) * size / max(roi.size)
        if roi.shape == "poly"
        else (size, size)
    )


def inside(roi, xy):
    v = (xy - roi.center) @ rotation(roi.angle)
    if roi.shape == "circle":
        return np.sum(v * v, axis=-1) <= (roi.size[0] / 2) ** 2
    if roi.shape == "rect":
        return np.all(abs(v) <= np.asarray(roi.size) / 2 + 1e-12, axis=-1)
    return shp.intersects_xy(shp.Polygon(roi.vertices), v[..., 0], v[..., 1])
