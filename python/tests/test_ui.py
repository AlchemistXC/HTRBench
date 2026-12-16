import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import numpy as np
import pytest
from htrbench import storage
from htrbench.canvas import template
from htrbench.model import Project, demo
from htrbench.ui import Window
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app):
    w = Window(demo())
    w.silent = True
    w.show()
    app.processEvents()
    yield w
    w.close()


def test_tabs_and_metrics(win, tmp_path):
    assert win.tabs.count() == 5 and "シートヒーター" in win.windowTitle()
    assert "校正" in win.tabs.tabText(0) and "配線抽出" in win.tabs.tabText(1)
    for j in range(5):
        win.tabs.setCurrentIndex(j)
        QApplication.processEvents()
        win.refresh()
        if j == 2:
            assert "6.61 W" in win.kpi.text() and "NaN" not in win.kpi.text()
            win.shape.setCurrentIndex(1)
            win.roi_fields[0].setValue(7)
            win.roi_fields[1].setValue(-4)
            win.set_roi()
            assert win.project.roi.shape == "circle" and win.project.roi.center == (
                7,
                -4,
            )
        elif j == 3:
            assert win.results.rowCount() == 2
            assert not any(
                "Q_Cu" in win.results.horizontalHeaderItem(k).text()
                for k in range(win.results.columnCount())
            )
            win.mode.setCurrentIndex(1)
            win.power.setValue(75)
            win.apply_compare()
            assert win.project.reference == 75
            win.mode.setCurrentIndex(2)
            win.end.setValue(120)
            win.apply_compare()
            assert win.project.end == 120
            from htrbench.reports import export

            assert export(win.project, tmp_path)[0]["E_HTR_J"] == 9000
        elif j == 4:
            assert win.results.rowCount() == 6


def test_single_and_rebuild(win, monkeypatch, tmp_path):
    win.bind(Project([demo().items[0]]))
    win.tabs.setCurrentIndex(1)
    win.extract()
    assert win.item.dirty and not win.item.edges
    assert not win.complete.isChecked() and not win.item.complete
    win.complete.click()
    assert win.item.complete
    win.tabs.setCurrentIndex(2)
    assert (
        not win.item.dirty
        and sum(e.length for e in win.item.edges) > 700
        and win.results.rowCount() > 0
    )
    win.tabs.setCurrentIndex(3)
    assert win.results.rowCount() == 1
    win.tabs.setCurrentIndex(1)
    win.extract()
    target = tmp_path / "single.htr"
    monkeypatch.setattr(
        "htrbench.ui.QFileDialog.getSaveFileName", lambda *args: (str(target), "")
    )
    win.save_project()
    assert storage.load(target).items[0].edges
    win.tabs.setCurrentIndex(0)
    win.pending["refs"] = [[50, 50], [150, 50], [50, 50], [110, 130]]
    for v in win.dist:
        v.setValue(25)
    assert win.scale_btn.isEnabled()
    win.apply_cal(False)
    assert not win.item.edges and win.item.cal.method == "scale"
    assert win.item.carrier.shape == win.item.image.shape[:2]


def test_unscaled_crop(win):
    win.cal_view.setCurrentIndex(0)
    win.start("crop")
    for pt in [(20, 25), (420, 365)]:
        win.do_press(np.array(pt), 1)
    assert win.item.crop and win.item.raw.shape[:2] == (341, 401)
    assert not win.project_btn.isEnabled() and all(
        v.value() == 0 for v in win.size_fields
    )
    assert not win.complete.isEnabled() and not win.item.complete
    win.start("corners")
    for pt in [(1, 1), (401, 1), (401, 341), (1, 341)]:
        win.do_press(np.array(pt), 1)
    for v in win.size_fields:
        v.setValue(100)
    assert win.project_btn.isEnabled()
    win.apply_cal(True)
    assert win.item.image.shape[:2] == (400, 400)


def test_mouse_and_exports(win, tmp_path):
    win.tabs.setCurrentIndex(4)
    QApplication.processEvents()
    cv = win.canvas

    def mouse(mm):
        return cv.mapFromScene(QPointF(*cv.xy(mm)))

    old = win.plan["plates"][0].center
    start = mouse(old)
    end = mouse([-44, 34])
    QTest.mousePress(cv.viewport(), Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(cv.viewport(), end)
    QTest.mouseRelease(cv.viewport(), Qt.MouseButton.LeftButton, pos=end)
    assert np.linalg.norm(np.subtract(win.plan["plates"][0].center, [-44, 34])) < 1
    win.undo()
    assert win.plan["plates"][0].center == old
    win.redo()
    win.start("origin")
    win.do_press(np.array([380.0, 260.0]), 1)
    assert win.plan["origin"] == [20, 10]
    for axis in "XY":
        win.start(axis)
        for pt in [[20, 10], win.plan["plates"][0].center, [-60, 55]]:
            win.do_press(win.item.cal.px(pt), 1)
    assert len(win.plan["dimensions"]) == 2
    for suffix in [".svg", ".png", ".pdf"]:
        path = tmp_path / ("layout" + suffix)
        win.render_tp(str(path))
        assert path.stat().st_size > 1000
    assert (
        template(tmp_path / "real.pdf", win.item, win.plan["plates"], [0, 0], "A4") == 1
    )
    assert (
        template(
            tmp_path / "large.pdf",
            win.item,
            win.plan["plates"],
            [0, 0],
            "A4",
            [(350, 300)],
        )
        >= 4
    )


def test_datum_and_brush(win):
    win.start("datum")
    original = win.item.cal.px(win.item.edges[0].points)
    win.do_press(np.array([280.0, 270.0]), 1)
    win.do_press(np.array([280.0, 200.0]), 1)
    assert win.item.cal.angle == 90
    np.testing.assert_allclose(
        win.item.cal.px(win.item.edges[0].points), original, atol=1e-10
    )
    win.tabs.setCurrentIndex(1)
    QTest.keyClick(win, Qt.Key.Key_1)
    assert win.brushmode.currentIndex() == 1
    win.do_press(np.array([5, 5]), 1)
    win.finish_drag(np.array([25, 25]))
    assert win.item.dirty and win.item.wire[14, 14]
    QTest.keyClick(win, Qt.Key.Key_2)
    assert win.brushmode.currentIndex() == 3
    win.undo()
    assert not win.item.wire[14, 14]


def test_history_and_preflight(win, tmp_path):
    from PIL import Image

    win.training()
    assert win.page == 4 and win.tp_mode.currentIndex() == 1
    before = storage.fingerprint(win.project)
    assert not win.coords[0].isEnabled()
    assert [w.value() for w in win.coords[:2]] == [-60, 40]
    win.render_tp(tmp_path / "record.svg")
    assert storage.fingerprint(win.project) == before
    assert len(win.preflight()) == 96
    win.apply_layout()
    win.coords[0].setValue(-64)
    win.change_plate()
    assert storage.fingerprint(win.project) != before
    win.view_record()
    assert win.coords[0].value() == -60 and win.plan["plates"][0].center[0] == -64
    for mode, n in enumerate([6, 6, 36, 4, 1, 18, 16]):
        win.tp_mode.setCurrentIndex(mode)
        win.refresh()
        assert win.results.rowCount() == n
    win.canvas.original_image(tmp_path / "raw.png", win.item.image.shape)
    with Image.open(tmp_path / "raw.png") as image:
        assert image.size == (1000, 1200)


def test_dimensions_follow_vertices(win):
    from htrbench.model import ROI

    win.tabs.setCurrentIndex(2)
    win.project.roi = ROI.polygon([[-10, -10], [10, -10], [10, 10], [-10, 10]])
    win.project.roi.angle = 90
    win.refresh()
    win.do_press(win.item.cal.px(win.project.roi.outline()[0]), 1)
    win.finish_drag(win.item.cal.px([15, -15]))
    assert win.project.roi.angle == 0
    np.testing.assert_allclose(win.project.roi.outline()[0], [15, -15])
    win.tabs.setCurrentIndex(4)
    win.canvas.orient(90)
    win.start("X")
    for pt in [[0, 0], win.plan["plates"][0].center, [0, 64]]:
        win.do_press(win.item.cal.px(pt), 1)
    label, dim = win.canvas.dim_labels[0]
    m = label.sceneBoundingRect().center()
    win.do_press(np.array([m.x(), m.y()]) + 0.5, 1)
    win.finish_drag(win.item.cal.px([-5, 61]))
    assert dim["text"] == [-5, 61]
    win.chain_dimensions()
    assert win.plan["chain"]
    win.canvas.orient(0)


def test_old_frame_and_separate_reanalysis(win, tmp_path):
    win.training()
    source = win.item
    win.tabs.setCurrentIndex(0)
    win.pending["refs"] = [[1, 1], [401, 1], [1, 1], [1, 401]]
    for v in win.dist:
        v.setValue(125)
    win.reproject.setChecked(True)
    win.apply_cal(False)
    assert source.image.shape[:2] == (1500, 1250)
    assert source.edges and source.plans["plates"][0].size == (40, 40)
    win.tabs.setCurrentIndex(4)
    win.view_record()
    assert win.display_item().image.shape[:2] == (1200, 1000)
    assert win.canvas.cal.method == "synthetic"
    win.render_tp(tmp_path / "old.svg")
    assert (tmp_path / "old.svg").stat().st_size > 1000
    win.times[2].setValue(40)
    win.times[3].setValue(5)
    win.recalculate()
    assert win.item.id != source.id
    assert source.trials["TP01"]["summary"]["common_s"] == 60
    assert win.item.trials["TP01"]["summary"]["common_s"] == 40
    assert win.results.rowCount() == 36
    assert not win.item.selected
