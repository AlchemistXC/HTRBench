from dataclasses import replace

import numpy as np
import pytest
from htrbench import physics as ph
from htrbench import reports, vision
from htrbench.geometry import Wires, inside
from htrbench.model import MODES, ROI, Circuit, Edge, Item, Thermal, demo


def test_rt_and_pwm():
    i = demo().items[0]
    w = Wires(i)
    c = i.circuit
    assert ph.resistance(c, 20) == pytest.approx(3.0375, abs=1e-12)
    assert ph.resistance(
        replace(c, mode="poly", poly=(0.002, 0.0001)), 30
    ) == pytest.approx(c.r0 * 1.03)
    assert ph.resistance(
        replace(c, mode="table", temperatures=(20, 60), resistances=(3, 4)), 40
    ) == pytest.approx(3.5)
    with pytest.raises(ValueError):
        ph.resistance(replace(c, coefficient=-1), 30)
    assert ph.electrical(w, c, 80, 13.5)["P_HTR_W"] == pytest.approx(
        53.5714285714, abs=1e-3
    )
    assert ph.electrical(w, c, 20, 48)["P_HTR_W"] == pytest.approx(
        60 * (48 / 13.5) ** 2, abs=1e-8
    )
    i.edges = [Edge([[0, 0], [30, 0]]), Edge([[0, 10], [60, 10]], 2)]
    assert ph.electrical(Wires(i), replace(c, topology="parallel", duty=0.4), 20, 13.5)[
        "P_HTR_W"
    ] == pytest.approx(24, abs=1e-10)


def test_parallel():
    i = demo().items[0]
    i.edges = [Edge([[-50, 0], [50, 0]]), Edge([[-50, 20], [50, 20]], 2)]
    i.circuit = Circuit(topology="parallel", branches=[3, 6], reference=2)
    r = ph.Analysis(i).evaluate(ROI(size=(40, 10)))
    assert r["L_ROI_mm"] == pytest.approx(40, abs=1e-9)
    assert r["R_ROI_ohm"] == pytest.approx(1.2, abs=1e-9)
    assert r["P_ROI_W"] == pytest.approx(24.3, abs=1e-9)
    state = ph.electrical(Wires(i), i.circuit, [20, 80], 13.5)
    np.testing.assert_allclose(state["R"], [3, 6.72], rtol=0, atol=1e-10)
    assert abs(state["P"].sum() - state["P_HTR_W"]) < 1e-10
    i.complete = False
    assert "P_ROI_W" not in ph.Analysis(i).evaluate(ROI())


def test_copper_time():
    i = demo().items[0]
    i.log = {
        "t": np.array([0.0, 1.0, 2.0]),
        "V": np.full(3, 13.0),
        "I": np.array([4.0, 4.0, 3.5]),
        "Cu": np.array([20, 21, 22]),
    }
    out = ph.time_curve(i, Wires(i), np.array([1.0]))
    assert np.allclose(out["P_HTR_W"], [52, 52, 45.5], rtol=0, atol=1e-12)
    assert abs(out["E_HTR_J"][-1] - 100.75) < 1e-12
    th = Thermal(mass=0.1, loss=10)
    assert abs(ph.copper(i.log, th)[1] - 38.6) < 0.02
    t = np.array([0, 0.7, 1.9, 3.1, 4.8, 7])
    np.testing.assert_allclose(
        ph.copper({"t": t, "Cu": 20 + 2 * t}, th), 77 + 0.2 * t, atol=1e-6, rtol=0
    )
    with pytest.raises(ValueError):
        Thermal(mass=-0.1)
    with pytest.raises(ValueError):
        ph.integral([1], [1])


def test_ode():
    i = demo().items[0]
    i.circuit.coefficient = 0
    i.thermal = Thermal(capacity=100, resistance=2)
    i.log.pop("I")
    out = ph.time_curve(i, Wires(i), np.array([1.0]))
    assert (
        max(abs(out["T_preview_C"] - 20 - 120 * (1 - np.exp(-out["t"] / 200)))) < 1e-3
    )


def clip(a, b, q):
    return Wires(Item(edges=[Edge([a, b])])).clip(q)[0]


def test_clipping():
    for angle in (0, 45, 90):
        v = np.array([np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))])
        assert abs(clip(-30 * v, 30 * v, ROI(size=(20, 5), angle=angle)) - 20) < 1e-12
    q = ROI(shape="circle", size=(20, 20))
    assert abs(clip([-20, 6], [20, 6], q) - 16) < 1e-12
    assert clip([-20, 10], [20, 10], q) == 0
    poly = ROI.polygon([(0, 0), (4, 0), (4, 4), (3, 4), (3, 1), (1, 1), (1, 4), (0, 4)])
    assert abs(clip([-1, 2], [5, 2], poly) - 2) < 1e-12
    assert abs(clip([-1, 0], [5, 0], poly) - 4) < 1e-12
    poly = replace(ROI.polygon([(-10, -2), (10, -2), (10, 2), (-10, 2)]), angle=90)
    assert abs(clip([-12, 0], [12, 0], poly) - 4) < 1e-12
    assert inside(poly, np.array([0, 8])) and not inside(poly, np.array([8, 0]))


def test_quadrants():
    i = demo().items[0]
    i.edges = [Edge([[-30, y], [30, y]]) for y in (-10, 10)] + [
        Edge([[x, -30], [x, 30]]) for x in (-10, 10)
    ]
    for angle in (0, 45, 90):
        r = ph.Analysis(i).evaluate(ROI(angle=angle))
        values = [r[f"Q{j}_ROI_W"] for j in range(1, 5)]
        assert np.ptp(values) < 0.15 and abs(sum(values) - r["P_ROI_W"]) < 1e-8
        assert abs(r["LR_diff_pct"]) + abs(r["TB_diff_pct"]) < 0.5
    for sign in (-1, 1):
        i.edges = [Edge(np.array([[5, 5], [15, 5]]) * sign)]
        r = ph.Analysis(i).evaluate(ROI())
        assert r["LR_diff_pct"] * sign > 99 and r["TB_diff_pct"] * sign > 99
    i.edges = [Edge([[-40, 0], [40, 0]])]
    r = ph.Analysis(i).evaluate(ROI())
    assert max(abs(r[f"Q{j}_ROI_W"] - 7.5) for j in range(1, 5)) < 1e-10


def test_heat_and_preview():
    source = np.zeros((50, 50))
    source[0, 0] = 8
    m = np.zeros_like(source, bool)
    m[:20, :20] = True
    out = ph.diffuse(source, m, Thermal(eta=0.7))
    assert abs(out.sum() - 5.6) < 1e-6 and not out[~m].any()
    assert ph.diffuse(source, m, Thermal(eta=0.7, diffusion="legacy")).sum() < 5.6
    i = demo().items[0]
    a = ph.Analysis(i)
    for roi in [
        ROI(),
        ROI(shape="circle"),
        ROI.polygon([(-20, -20), (20, -20), (20, 20), (-20, 20)]),
    ]:
        r = a.evaluate(roi)
        assert abs(r["powerDensity_W_m2"] / r["powerDensity_W_cm2"] - 1e4) < 1e-7
        assert all(v == r[k] for k, v in a.evaluate(roi, True).items())
        assert np.all(np.diff([r[f"Ring_{d}mm_L_mm"] for d in roi.rings]) >= 0)
    assert abs(r["P_ROI_W"] - a.evaluate(ROI())["P_ROI_W"]) < 1e-9
    i.edit(i.wire)
    with pytest.raises(ValueError):
        a.evaluate(ROI())


def test_internal_reference_and_cold():
    it = Item(
        raw=np.full((300, 400), 200, "uint8"), raw_mask=np.zeros((300, 400), bool)
    )
    it.raw_mask[29:270, 39:360] = True
    vision.rectify(
        it, 2, [[100, 100], [200, 100], [200, 200], [100, 200]], [50, 50], True
    )
    assert (
        it.image.shape[0] > 200 and it.image.shape[1] > 300 and it.carrier.sum() > 70000
    )
    it.edges = [Edge(it.cal.mm([[200, 120], [290, 120]]))]
    _, heat = ph.field(it, Wires(it), [10])
    assert abs(heat.sum() - 6.5) < 1e-6
    line = np.zeros((600, 600), bool)
    line[299, 99:500] = True
    edges, _ = vision.trace(line, it.cal, line)
    assert len(edges) == 1 and not edges[0].hot


def test_comparison_and_batch(tmp_path):
    p = demo()
    a, b = p.items
    b.edges = a.edges
    b.cal.origin = (260, 325)
    p.end = 100
    r = ph.compare(p)
    assert abs(r[0][0]["L_ROI_mm"] - r[1][0]["L_ROI_mm"]) < 1e-9
    assert r[0][0]["P_ROI_W"] < r[1][0]["P_ROI_W"]
    p.mode = MODES[1]
    r = ph.compare(p)
    assert abs(r[0][0]["P_ROI_W"] - r[1][0]["P_ROI_W"]) < 1e-8
    p.mode = MODES[2]
    r = ph.compare(p)
    assert all(v[0]["E_HTR_J"] == 6000 for v in r)
    assert abs(r[0][0]["E_ROI_J"] - r[1][0]["E_ROI_J"]) < 1e-6
    rows = reports.batch(p, [ROI(), ROI(name="Offset", center=(20, 0))], tmp_path)
    assert len(rows) == 4
    for f in (
        "HTR_comparison.csv",
        "HTR_overlay.png",
        "P_ROI_vs_T.png",
        "HTR_report.html",
    ):
        assert (tmp_path / "roi_001" / f).is_file()
    assert (tmp_path / "HTR_batch_summary.csv").is_file()
