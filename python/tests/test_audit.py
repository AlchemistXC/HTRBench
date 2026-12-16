import csv
from copy import deepcopy

import numpy as np
import pytest
from htrbench import audit, logger, storage, trial, vision
from htrbench.model import SLOTS, demo


def fixture(tmp_path):
    p = demo()
    i = p.items[0]
    plates = trial.plates_default(i)
    i.plans = {
        "assigned": "TP01",
        "plates": plates,
        "targets": deepcopy(plates),
        "origin": [0, 0],
        "templates": {},
        "dimensions": [],
        "marks": [[0, 1]],
        "checks": {"forbidden": []},
    }
    i.instruments = {"P01": {"probe_id": "A", "mass_g": "33.5", "thickness_mm": 2}}
    plates[0].center = tuple(np.add(plates[0].center, [0.25, 0]))
    source = tmp_path / "計測.csv"
    t = [-5000, -3000, -1000, 0, 1400, 2800, 5800, 7000, 9600, 11000]
    with source.open("w", newline="", encoding="cp932") as f:
        w = csv.writer(f)
        w.writerow(
            ["時間_ms", "発熱線温度", "銅板1_K", "P02", "P03", "P04", "P05", "P06"]
        )
        for ms in t:
            s = max(0, ms / 1000)
            w.writerow(
                [ms, 20 + s * 10, 293.15 + s, *[20 + j * s for j in range(2, 7)]]
            )
    headers, rows = logger.read_csv(source)
    log = logger.convert(headers, rows, tp=True)
    cfg = {"start": 0, "off": 10, "common": 4, "post": 1, "baseline": 5}
    return p, [
        i,
        trial.schedule()[1],
        plates,
        log,
        source,
        logger.suggest(headers),
        cfg,
    ]


def test_replay_and_change_detection(tmp_path):
    p, args = fixture(tmp_path)
    i = args[0]
    trial.freeze(*args)
    path = tmp_path / "demo.htr"
    storage.save(p, path)
    i = storage.load(path).items[0]
    rows = audit.verify(i, tmp_path)
    assert len(rows) == 6 and all(r["status"] == "consistent" for r in rows)
    assert rows[0]["dT_common_C"] == pytest.approx(4) and rows[0][
        "dT_100_C"
    ] == pytest.approx(8)
    snapshot = i.trials["TP01"]
    pos = snapshot["rows"][0]
    assert pos["probe_id"] == "A" and pos["mass_g"] == 33.5
    assert pos["temperature_channel"] == "銅板1_K" and pos["delta_X_mm"] == 0.25
    trial.export_trials(i, tmp_path / "export")
    with (tmp_path / "export" / "times.csv").open(encoding="utf-8-sig") as f:
        first = next(csv.DictReader(f))
        assert first["original_time"] == "-5000" and float(first["t_relative_s"]) == -5
    args[4].write_bytes(b"edited")
    assert audit.verify(i, tmp_path)[0]["status"] == "source error"
    assert audit.verify(i)[0]["status"] == "consistent"
    snapshot["rows"][0]["dT_100_C"] += 1
    assert audit.verify(i)[0]["detail"] == "dT_100_C"
    snapshot["log"]["Tw"][0] += 2
    assert audit.verify(i)[0]["status"] == "source error"


def test_new_analysis_does_not_overwrite(tmp_path):
    p, args = fixture(tmp_path)
    trial.freeze(*args)
    before = storage.fingerprint(p)
    new = audit.recalculate(args[0], 7, 3, 0)
    rec = new.trials["TP01"]
    assert (
        rec["rows"][0]["dT_common_C"] == pytest.approx(7)
        and "peak_C" not in rec["rows"][0]
    )
    assert rec["meta"]["parent_item"] == args[0].id != new.id
    assert audit.verify(new)[0]["status"] == "consistent"
    assert before == storage.fingerprint(p)
    with pytest.raises(ValueError):
        audit.recalculate(args[0], 7, 15, 0)
    assert before == storage.fingerprint(p)


def test_source_mismatch_and_sensor_reuse(tmp_path):
    _, args = fixture(tmp_path)
    with pytest.raises(ValueError, match="同期"):
        trial.freeze(*args, meta={"sync": "unconfirmed"})
    with pytest.raises(ValueError, match="同期"):
        trial.freeze(*args, meta={"sync": "verified"})
    with pytest.raises(ValueError, match="センサー"):
        trial.instruments({"P01": {"probe_id": "A"}, "P02": {"probe_id": "A"}})
    with pytest.raises(ValueError, match="厚さ"):
        trial.instruments({"P06": {"thickness_mm": "-1"}})
    args[3]["P01"][0] = 500.0
    with pytest.raises(ValueError, match="CSV"):
        trial.freeze(*args)
    assert not args[0].trials and not args[0].frames


def test_reprojection_and_frozen_history(tmp_path):
    p, args = fixture(tmp_path)
    i = args[0]
    trial.freeze(*args)
    before = i.cal.px(i.plans["plates"][0].center)
    original = i.image.copy()
    i.datum([200, 220], [180, 150])
    assert np.allclose(i.cal.px(i.plans["plates"][0].center), before)
    assert i.plans["plates"][0].angle == pytest.approx(-i.cal.angle)
    assert "assigned" not in i.plans
    points = [[25, 25], [425, 25], [425, 425], [25, 425]]
    vision.rectify(i, 4, points, [125, 125], True, retain=True)
    assert not i.complete and i.edges and i.plans["plates"][0].size == (40.0, 40.0)
    assert i.edges[0].length == pytest.approx(726 * 1.25)
    assert i.image.shape != original.shape
    assert [q.name for q in i.plans["plates"]] == list(SLOTS)
    path = tmp_path / "updated.htr"
    storage.save(p, path)
    updated = storage.load(path).items[0]
    frozen = updated.frame(updated.trials["TP01"])
    assert np.array_equal(frozen.image, original)
    assert frozen.edges[0].length == 726 and frozen.cal.angle == 0
    assert all(r["status"] == "consistent" for r in audit.verify(updated))
    assert not updated.clone().frames
