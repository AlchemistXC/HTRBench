"""Electrical model, thermal proxy and measurement analysis, independent of Qt."""

import numpy as np
from scipy.integrate import cumulative_trapezoid, solve_ivp
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter
from scipy.signal import savgol_filter

from .geometry import Wires, inside, ring
from .model import MODES, check

TEMPS = np.arange(20.0, 101.0, 5.0)


def resistance(c, T):
    dt = np.asarray(T) - c.t0
    if c.mode == "table":
        val = PchipInterpolator(c.temperatures, c.resistances)(T)
    else:
        coeff = c.poly if c.mode == "poly" else [c.coefficient]
        val = c.r0 * np.polynomial.polynomial.polyval(dt, [1.0, *coeff])
    check(np.isfinite(val).all() and np.all(val > 0), "R(T) が正の有限値ではありません")
    return val


def electrical(w, c, T, V):
    check(np.isfinite(V) and V >= 0, "電圧を確認してください")
    ids = w.branches if c.topology == "parallel" else np.ones_like(w.branches)
    groups, rev = np.unique(ids, return_inverse=True)
    total = np.bincount(rev, weights=w.lengths)
    if c.topology == "parallel" and len(c.branches):
        check(len(c.branches) == len(groups), "分岐 ID と抵抗の数が一致しません")
        r0 = np.asarray(c.branches)
    else:
        r0 = c.r0 * total * np.sum(1 / total)
    mult = resistance(c, T) / resistance(c, c.t0)
    r = r0[rev] * w.lengths / total[rev] * mult
    rb = np.bincount(rev, weights=r)
    ib = V / rb
    power = c.duty * r * ib[rev] ** 2
    return {
        "R": r,
        "P": power,
        "Rb": rb,
        "Ib": ib,
        "R_HTR_ohm": 1 / np.sum(1 / rb),
        "P_HTR_W": float(power.sum()),
        "I_A": c.duty * ib.sum(),
    }


def diffuse(source, mask, thermal):
    check(np.all(np.isfinite(source)) and np.all(source >= 0), "熱源を確認してください")

    def blur(x):
        return gaussian_filter(
            x.astype(float),
            thermal.sigma,
            mode="constant",
            radius=int(np.ceil(2 * thermal.sigma)),
        )

    if thermal.diffusion == "legacy":
        return thermal.eta * blur(source)
    m = mask | (source > 0)
    return thermal.eta * m * blur(source / np.maximum(blur(m), np.finfo(float).tiny))


def field(item, w, power):
    h, b = item.image.shape[:2]
    bounds = item.cal.mm([[0, 0], [b, 0], [0, h], [b, h]])
    left, bottom = np.floor(bounds.min(axis=0)).astype(int)
    right, top = np.ceil(bounds.max(axis=0)).astype(int)
    check(
        (right - left) * (top - bottom) <= 6_000_000,
        "熱拡散領域が大きすぎます。尺度を確認してください",
    )
    xx, yy = np.meshgrid(np.arange(left, right) + 0.5, np.arange(bottom, top) + 0.5)
    xy = np.stack([xx, yy], axis=-1)
    source = np.zeros(xx.shape)
    for a, b, ds, k in zip(w.a, w.b, w.ds, w.idx):
        count = max(1, int(np.ceil(2 * ds)))
        pts = a + ((np.arange(count) + 0.5) / count)[:, None] * (b - a)
        ix, iy = (np.floor(pts).astype(int) - [left, bottom]).T
        ok = (ix >= 0) & (iy >= 0) & (ix < right - left) & (iy < top - bottom)
        np.add.at(source, (iy[ok], ix[ok]), ds / count * power[k] / w.lengths[k])
    m = np.ones(xx.shape, bool)
    if item.carrier is not None:
        u, v = np.moveaxis(np.floor(item.cal.px(xy) + 0.5).astype(int) - 1, -1, 0)
        h, b = item.carrier.shape
        m = (u >= 0) & (v >= 0) & (u < b) & (v < h)
        m[m] = item.carrier[v[m], u[m]]
    return xy, diffuse(source, m, item.thermal)


def integral(t, power):
    check(len(t) >= 2 and np.all(np.diff(t) > 0), "時刻は昇順で指定してください")
    return cumulative_trapezoid(power, t, initial=0)


def copper(log, thermal):
    if (
        "Cu" not in log
        or not thermal.mass
        or not thermal.loss
        or log.get("unassigned", False)
    ):
        return None
    t, y = np.asarray(log["t"]), np.asarray(log["Cu"])
    check(len(t) >= 2 and np.all(np.diff(t) > 0), "銅板の時刻が不正です")
    window = min(9, 2 * ((len(t) - 1) // 2) + 1)
    dt = np.diff(t)
    if window >= 5 and abs(dt - np.median(dt)).max() <= 1e-3 * np.median(dt):
        smooth = savgol_filter(y, window, 2)
    else:
        smooth = np.empty_like(t, float)
        for j in range(len(t)):
            a = slice(max(0, j - window // 2), j + window // 2 + 1)
            smooth[j] = np.polyfit(t[a] - t[j], y[a], min(2, len(t[a]) - 1))[-1]
    return (
        thermal.mass * thermal.cp * np.gradient(smooth, t)
        + (smooth - log.get("Ta", 20)) / thermal.loss
    )


def time_curve(item, w, fraction):
    log, c, th = item.log, item.circuit, item.thermal
    if "V" not in log or ("I" not in log and "Tw" not in log):
        return None
    t, V = np.asarray(log["t"]), np.asarray(log["V"])
    T = log.get("Tw", np.full_like(t, c.t0, dtype=float))
    check(
        len(t) == len(V) == len(T) and np.isfinite([t, V, T]).all() and min(V) >= 0,
        "電圧と時系列を確認してください",
    )
    # Common wire temperature gives every branch the same resistance multiplier.
    nominal = electrical(w, c, c.t0, c.voltage)
    if "I" in log:
        power = V * log["I"]
        check(np.isfinite(power).all(), "電流の欠損を確認してください")
    else:
        power = (
            nominal["P_HTR_W"]
            * (V / c.voltage) ** 2
            * resistance(c, c.t0)
            / resistance(c, T)
        )
    roi = power * (nominal["P"] @ fraction / nominal["P_HTR_W"])
    out = {
        "t": t,
        "P_HTR_W": power,
        "P_ROI_W": roi,
        "E_HTR_J": integral(t, power),
        "E_ROI_J": integral(t, roi),
        "source": "VI" if "I" in log else "R(T) model",
    }
    if th.capacity and th.resistance:
        amb = np.atleast_1d(log.get("Ta", 20))[0]

        def rhs(_, temp):
            return (
                c.duty * V[0] ** 2 / resistance(c, temp) - (temp - amb) / th.resistance
            ) / th.capacity

        out["T_preview_C"] = solve_ivp(
            rhs, (t[0], t[-1]), [amb], t_eval=t, rtol=1e-9, atol=1e-10
        ).y[0]
    return out


class Analysis:
    """One prepared electrical state and grid per specimen and operating point."""

    def __init__(self, item, T=None, V=None):
        self.item = item
        self.revision = item.revision
        self.w = Wires(item)
        self.state = None
        if item.complete and not item.crop:
            c = item.circuit
            self.state = electrical(
                self.w, c, c.t0 if T is None else T, c.voltage if V is None else V
            )
            self.xy, self.heat = field(item, self.w, self.state["P"])

    def evaluate(self, roi, preview=False):
        check(
            self.revision == self.item.revision and not self.item.dirty,
            "配線が変更されました",
        )
        w = self.w
        if preview:
            lens = w.clip(roi)
        else:
            lens, count, nearest, quad = w.clip(roi, True)
        length = float(lens.sum())
        result = {"HTR": self.item.name, "L_ROI_mm": length}
        if not preview:
            result.update(wireEntryCount=count, d_min_mm=nearest)
        if not self.state:
            return result
        s = self.state
        fraction = lens / w.lengths
        p = s["P"] @ fraction
        flux = self.heat[inside(roi, self.xy)]
        result.update(P_ROI_W=p, P_diffused_W=flux.sum())
        if preview:
            return result
        q = (s["P"] / w.lengths) @ quad
        cu = copper(self.item.log, self.item.thermal)
        result.update(
            R_ROI_ohm=s["R"] @ fraction,
            P_HTR_W=s["P_HTR_W"],
            Q_Cu_W=None if cu is None else cu[-1],
            eta_ROI_pct=100 * p / max(s["P_HTR_W"], 1e-16),
            powerDensity_W_cm2=100 * p / roi.area,
            powerDensity_W_m2=1e6 * p / roi.area,
            CV_internal=float(flux.std(ddof=1 if len(flux) > 1 else 0) / flux.mean())
            if len(flux) and flux.mean() > 0
            else None,
            LR_diff_pct=100 * q @ [1, -1, -1, 1] / p if p > 0 else None,
            TB_diff_pct=100 * q @ [1, 1, -1, -1] / p if p > 0 else None,
        )
        for k, val in enumerate(q, 1):
            result[f"Q{k}_ROI_W"] = val
        for size in roi.rings:
            local = w.clip(ring(roi, size))
            name = f"Ring_{size:g}mm_"
            result[name + "L_mm"] = local.sum()
            result[name + "P_W"] = s["P"] @ (local / w.lengths)
            result[name + "DeltaP_W"] = result[name + "P_W"] - p
        return result

    def curves(self, roi, drives=None):
        c = self.item.circuit
        check(self.state, "全回路を確認してください")
        frac = self.w.clip(roi) / self.w.lengths
        drives = c.drives if drives is None else drives
        temp = np.array(
            [[electrical(self.w, c, t, v)["P"] @ frac for t in TEMPS] for v in drives]
        )
        return temp, time_curve(self.item, self.w, frac)


def compare(project, roi=None):
    roi = roi or project.roi
    items = [i for i in project.items if i.selected]
    check(
        items and all(i.complete and not i.crop for i in items),
        "比較対象の全回路を確認してください",
    )
    end = project.end
    mode = project.mode
    check(mode in MODES and project.reference > 0, "比較条件を確認してください")
    if mode == MODES[2]:
        check(all("t" in i.log for i in items), "全試料の電力記録が必要です")
        if end is None:
            end = min(i.log["t"][-1] for i in items)
    output = []
    for item in items:
        analysis = Analysis(item, 20)
        row = analysis.evaluate(roi)
        temp, series = analysis.curves(roi, [item.circuit.voltage])
        scale = 1.0
        row.update(E_ROI_J=None, E_HTR_J=None)
        if mode == MODES[1]:
            scale = project.reference / row["P_HTR_W"]
            temp[0, :] = row["P_ROI_W"] * scale
        if mode == MODES[2]:
            check(
                series is not None
                and series["t"][0] == 0
                and 0 < end <= series["t"][-1],
                "記録は 0 秒から終了時間まで必要です",
            )
            energy = np.interp(end, series["t"], series["E_HTR_J"])
            check(energy > 0, "積算電力が不足しています")
            scale = project.reference * end / energy
            row.update(
                E_HTR_J=project.reference * end,
                E_ROI_J=scale * np.interp(end, series["t"], series["E_ROI_J"]),
            )
            temp *= scale
        row["Scale"] = scale
        for key in row:
            if key != "Q_Cu_W" and (
                key.endswith("_W") or key.startswith("powerDensity_W")
            ):
                row[key] *= scale
        if series is not None:
            factor = (
                scale
                if mode != MODES[1]
                else project.reference
                / np.maximum(series["P_HTR_W"], np.finfo(float).eps)
            )
            for name in ("HTR", "ROI"):
                series[f"P_{name}_W"] *= factor
                series[f"E_{name}_J"] = integral(series["t"], series[f"P_{name}_W"])
        output.append((row, temp[0], series))
    return output
