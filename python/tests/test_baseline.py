import csv
from pathlib import Path

import numpy as np
import pytest
from htrbench import storage, vision
from htrbench.model import MODES, Calibration, Item, demo
from htrbench.physics import compare


@pytest.mark.parametrize("mode", MODES)
def test_matlab_parity(mode):
    p = demo()
    p.mode = mode
    p.end = 120
    with (Path(__file__).parent / "reference" / (mode + ".csv")).open(
        encoding="utf-8-sig"
    ) as f:
        expected = list(csv.DictReader(f))
    for ref, (actual, _, _) in zip(expected, compare(p), strict=True):
        assert actual.keys() == ref.keys()
        for k, v in ref.items():
            if k == "HTR":
                assert v == actual[k]
            elif v == "NaN":
                assert actual[k] is None
            else:
                assert float(v) == pytest.approx(actual[k], abs=1e-9)


def test_roundtrip(tmp_path):
    p = demo()
    f = tmp_path / "送付.htr"
    storage.save(p, f)
    r = storage.load(f)
    assert len(r.items) == 2
    assert list(r.roi.size) == [40, 40] and list(r.roi.rings) == [50, 60, 80]
    assert r.items[0].circuit.r0 == pytest.approx(3.0375)
    assert r.items[0].edges[0].length == 726
    assert np.array_equal(p.items[0].carrier, r.items[0].carrier)
    r.items[0].edit(p.items[0].wire)
    with pytest.raises(ValueError):
        storage.save(r, f)
    assert storage.load(f).items[0].edges[0].length == 726


@pytest.mark.parametrize("noise", [0, 0.012])
@pytest.mark.parametrize("shape", ["line", "diagonal", "sine", "circle"])
def test_length(noise, shape):
    t = np.linspace(-1, 1, 2001)
    x, y = t * 50, t * 0
    if shape == "diagonal":
        x = y = t * 40
    if shape == "sine":
        y = 10 * np.sin(2 * np.pi * x / 40)
    if shape == "circle":
        a = np.linspace(0, 2 * np.pi, 3001)
        x, y = 35 * np.cos(a), 35 * np.sin(a)
    expected = (
        2 * np.pi * 35 if shape == "circle" else np.hypot(np.diff(x), np.diff(y)).sum()
    )
    img = 0.9 + np.random.default_rng(14).normal(0, noise, (600, 600))
    mask = np.zeros_like(img, bool)
    mask[np.rint(299 - y * 4).astype(int), np.rint(299 + x * 4).astype(int)] = True
    img[vision.ndi.binary_dilation(mask)] = 0.08
    result = vision.extract(img, width=4, min_area=5)
    edges, counts = vision.trace(result, Calibration())
    measured = sum(e.length for e in edges)
    print(shape, noise, measured, expected, counts)
    assert abs(measured / expected - 1) < 0.02


def test_carrier():
    y, x = np.mgrid[1:241, 1:321]
    target = (((x - 160) / 105) ** 2 + ((y - 120) / 82) ** 2 <= 1) & ~(
        (x > 215) & (y < 100)
    )
    m = vision.carrier(np.where(target, 175, 245).astype("uint8"))
    assert (m & target).sum() / (m | target).sum() > 0.94
    assert m[119, 159] and not m[0, 0]
    with pytest.raises(ValueError):
        vision.carrier(np.ones((120, 160), np.uint8))
    m = vision.carrier(
        vision.read_image(Path(__file__).parents[2] / "htr_photo_generated.png")
    )
    y, x = np.nonzero(m)
    assert (
        y.max() + 1 < 0.93 * m.shape[0]
        and x.min() + 1 > 0.1 * m.shape[1]
        and m.mean() > 0.5
    )


def test_calibration():
    c = Calibration(origin=(307.2, 284.6), angle=23)
    pts = np.array([[-45, -20], [0, 0], [37, 51]])
    assert abs(c.mm(c.px(pts)) - pts).max() < 1e-9
    i = Item(raw=np.ones((100, 200), np.uint8))
    vision.rectify(i, 4, [[1, 1], [200, 1], [200, 100], [1, 100]], (50, 25), True)
    assert i.image.shape == (100, 200) and i.cal.origin == (100, 50)
    i.raw = np.zeros((240, 320), np.uint8)
    pts = [[30, 30], [130, 30], [50, 50], [110, 130]]
    assert vision.scale_fit(pts, [50, 50]) == (0.5, 0)
    vision.rectify(i, 2, pts, (50, 50))
    assert i.image.shape == (240, 320)
    q = [[20, 20], [220, 30], [210, 180], [30, 170]]
    for width in (100, 80):
        vision.rectify(
            i, 2, q, (100, 80), True, ([q[0], q[1], q[1], q[2]], [width, 80])
        )
        assert i.cal.error < 1e-9 if width == 100 else i.cal.error > 5


def test_brush_and_patches(tmp_path):
    wire = np.zeros((30, 30), bool)
    cold = wire.copy()
    vision.brush(wire, cold, [[5, 5], [25, 25]], 2, "add")
    vision.brush(wire, cold, [[15, 15]], 2, "cold")
    assert wire[14, 14] and cold[14, 14]
    assert vision.patches(demo().items[0], tmp_path) == 4
    m = vision.read_image(tmp_path / "mask_0001.png")
    assert m.shape[:2] == (512, 512) and set(np.unique(m)) == {0, 255}
    with pytest.raises(ValueError):
        vision.onnx(m, tmp_path / "missing.onnx")
