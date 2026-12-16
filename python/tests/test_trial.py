import csv
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
from htrbench import storage, trial
from htrbench.logger import SENSORS, convert, read_csv
from htrbench.model import SLOTS, demo


def test_mapping(tmp_path):
    for titles, encoding in [
        ("时间,电压,电流", "utf8"),
        ("時間_ms,電圧_mV,電流_mA,銅板温度_K", "cp932"),
    ]:
        f = tmp_path / "test.csv"
        f.write_text(
            titles
            + (
                "\n0,13,4\n1,12,3"
                if encoding == "utf8"
                else "\n0,13500,4000,293.15\n1000,13000,3700,295.15"
            ),
            encoding=encoding,
        )
        data = convert(*read_csv(f))
        np.testing.assert_allclose(data["t"], [0, 1])
        assert data["I"][0] == 4
        if "Cu" in data:
            np.testing.assert_allclose(data["Cu"], [20, 22], atol=1e-10)
    data = convert(
        ["Clock", "U", "J"],
        [["0", "12", "2"], ["500", "12", "2"]],
        {"t": ("Clock", "ms"), "V": ("U", "V"), "I": ("J", "A")},
    )
    assert data["t"][-1] == 0.5


def signals():
    t = np.arange(-5.0, 15.0)
    return dict(
        t=t,
        Tw=20 + t.clip(0) * 9,
        **{p: 20 + t.clip(0) * (j + 1) for j, p in enumerate(SENSORS)},
    )


def test_optional_electricity():
    log = signals()

    def read():
        summary, obs = trial.analyse(log, 0, 10, 6, post=3, drive="DC")
        assert obs["P02"]["dT_common_C"] == 12
        assert summary["t100_s"] == pytest.approx(80 / 9)
        assert obs["P02"]["dT_100_C"] == pytest.approx(160 / 9)
        assert obs["P02"]["delay_s"] == 3
        return summary["E_HTR_J"]

    assert read() is None
    log["V"] = log["t"] * 0 + 12
    assert read() is None
    log["I"] = np.full(20, np.nan)
    log["I"][[5, 15]] = 2
    assert read() is None
    log["Wh"] = (log["t"] + 5) / 3600
    assert read() == pytest.approx(10)
    del log["Wh"]
    log["I"][:] = 2
    assert read() == pytest.approx(240)
    assert trial.analyse(log, 0, 10, 6)[0]["E_HTR_J"] is None
    del log["P02"]
    summary, obs = trial.analyse(log, 0, 5, 7)
    assert summary["t100_s"] is None and obs["P02"]["status"] == "missing"
    assert obs["P01"]["dT_common_C"] is None


def test_rotation_and_snapshots(tmp_path):
    p = demo()
    i = p.items[0]
    slots = trial.plates_default(i)
    sched = trial.schedule()
    assert sched == trial.schedule(
        Path(__file__).parents[2] / "docs" / "TP_16_candidate.csv"
    )
    f = tmp_path / "logger.csv"
    cfg = {"start": 0, "off": 10, "common": 5}
    for j, row in enumerate(sched):
        log = signals()
        log["Ta"] = log["t"] * 0 + 20 + j / 100
        with f.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(log)
            writer.writerows(zip(*log.values()))
        imported = convert(*read_csv(f), tp=True)
        trial.freeze(i, row, slots, imported, f, {}, cfg)
    with pytest.raises(ValueError):
        trial.freeze(i, sched[0] | {"run_id": "new"}, slots, imported, f, {}, cfg)
    slots[0].center = (123, 123)
    storage.save(p, tmp_path / "test.htr")
    i = storage.load(tmp_path / "test.htr").items[0]
    assert i.trials["TP00"]["plates"][0].center != [123, 123]
    pairs = trial.paired(i.trials)
    assert len(pairs) == 18 and all(abs(v["delta_C"]) < 1e-12 for v in pairs)
    trial.export_trials(i, tmp_path)
    for name in (*SENSORS, *SLOTS):
        counts = Counter(
            v["condition"]
            for r in list(i.trials.values())[1:]
            for v in r["rows"]
            if name in [v["plate"], v["slot"]]
        )
        assert counts == Counter(M=3, X=3, I=3, O=3, G10=1, G22=1, G34=1)
    del i.trials["TP01"]
    assert len(trial.paired(i.trials)) < 18


def test_planning():
    axes = [[(x, y), (x, y / 3)] for y in [60, -60] for x in [-48, 0, 48]]
    row = trial.schedule()[1]
    p = trial.planned(row, axes, 12)
    assert p[0].center == (-48, 10)
    assert p[4].center == (-6, -40)
    assert trial.planned(row, axes, 12, alternative=True)[4].center == (0, -22)
    i = demo().items[0]
    assert trial.placement(i, p)[0]["overlap_mm2"] > 0
    assert len(trial.recommend(i, axes)) == 6


def test_sources_remain_distinct():
    from htrbench.model import Circuit

    data = signals()
    data["V"] = np.full_like(data["t"], 12.0)
    rt = Circuit(mode="table", temperatures=(0, 120), resistances=(3, 3))
    cfg = {"start": 0, "off": 10, "common": 6, "verified_rt": rt, "drive": "DC"}
    a, y = trial.analyse(data, **cfg)
    assert a["E_HTR_J"] is None and abs(a["E_HTR_est_J"] - 480) < 1e-9
    b, z = trial.analyse(data, **cfg, meter_wh=(1, 1.1))
    assert abs(b["E_HTR_J"] - 360) < 1e-9 and y == z
    data["I"] = np.full_like(data["t"], 3.0)
    assert trial.analyse(data, 0, 10, 6, drive="PWM")[0]["E_HTR_J"] is None
    data["Power"] = np.full_like(data["t"], 40.0)
    assert trial.analyse(data, 0, 10, 6, drive="PWM")[0]["E_HTR_J"] == 400
    with pytest.raises(ValueError):
        trial.analyse(data, **(cfg | {"verified_rt": Circuit()}))
    with pytest.raises(ValueError):
        trial.analyse(data, **cfg, meter_wh=(1, 0.8))
    with pytest.raises(ValueError):
        convert(
            ["t", "T"],
            [["0", "0"], ["1", "1"]],
            {"t": ("t", "s"), "Tw": ("T", "K"), "P01": ("T", "K")},
            True,
        )


def test_synthetic_study(tmp_path):
    from htrbench import study
    from htrbench.example import generate

    generate(tmp_path)
    project = storage.load(tmp_path / "after.htr")
    item = project.items[0]
    trials = item.trials
    assert len(trials) == 16 and all(
        r["summary"]["E_HTR_J"] is None for r in trials.values()
    )
    (a,) = study.associations(trials)
    assert a["n"] == 90 and a["runs"] == 15
    assert a["held_run_centered_RMSE_C"] < 0.07 and 0.8 < a["L_in_C_per_10mm"] < 1.1
    grid = study.grid_rows(trials)
    assert len(grid) == 18 and all(r["Z"] for r in grid if r["condition"] == "G34")
    assert {r["offset_mm"] for r in grid} == {10, 22, 34}
    assert "<circle" in study.grid_plot(grid)[0]
    for metric in ("dT_common_C", "dT_100_C"):
        pairs = trial.paired(trials, metric)
        assert len(pairs) == 18
        assert all(r["complete_rounds"] == 3 for r in study.contrast_summary(pairs))
    trials["TP01"]["meta"]["assembly"] = "changed"
    assert len(trial.paired(trials)) < 18
    assert study.grid_plot(study.grid_rows(trials)) is None
    trials["TP01"]["meta"]["assembly"] = "SYNTHETIC"
    for r in trials.values():
        for cell in r["rows"]:
            cell["L_in_mm"] = 120.0
    assert (
        study.associations(trials)[0]["status"] == "insufficient independent variation"
    )
    out = tmp_path / "results"
    assert len(read_csv(out / "plates.csv")[1]) == 96
    assert len(read_csv(out / "runs.csv")[1]) == 16
    assert len(read_csv(out / "times.csv")[1]) == 1696
    assert "合成データ" in (out / "TP_report.html").read_text(encoding="utf8")
