"""HTRBench desktop shell. Core modules never import this module."""

import math
import os
import traceback
from dataclasses import replace
from functools import partial
from pathlib import Path

import cv2 as cv
import numpy as np
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QFont, QFontDatabase, QKeySequence, QShortcut
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QInputDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStackedWidget,
    QTabBar,
    QVBoxLayout,
)

from . import logger, physics, reports, storage, trial, vision
from .canvas import Canvas
from .interact import Interaction
from .model import MODES, ROI, Item, Project, check, demo
from .tp_ui import TrialUI
from .widgets import (
    STYLE,
    Mapping,
    btn,
    checked,
    combo,
    label,
    number,
    panel,
    put,
    row,
    scroll,
    table,
)


def numbers(s):
    return tuple(float(x) for x in s.replace("，", ",").replace(",", " ").split())


class Window(TrialUI, Interaction, QMainWindow):
    def __init__(self, project=None):
        super().__init__()
        if not QFontDatabase.families() and "WINDIR" in os.environ:
            for font in (
                "YuGothM.ttc",
                "YuGothB.ttc",
                "meiryo.ttc",
                "msyh.ttc",
                "arial.ttf",
            ):
                QFontDatabase.addApplicationFont(
                    str(Path(os.environ["WINDIR"]) / "Fonts" / font)
                )
            QApplication.setFont(QFont("Yu Gothic UI", 10))
        self.setWindowTitle("HTRBench   /   シートヒーター熱電解析")
        if QApplication.platformName() == "windows":
            hints = QApplication.styleHints()
            if hasattr(hints, "setColorScheme"):
                hints.setColorScheme(Qt.ColorScheme.Light)
            available = self.screen().availableGeometry()
            self.resize(
                min(1480, available.width() - 20), min(920, available.height() - 55)
            )
        else:
            self.resize(1480, 920)
        self.setStyleSheet(STYLE)
        self.silent = False
        self.busy = False
        self.tool = ""
        self.undo_stack = []
        self.redo_stack = []
        self.canvas = Canvas()
        self.canvas.clicked.connect(self.press)
        self.canvas.moved.connect(self.move_at)
        self.canvas.released.connect(self.release_at)
        self.cursor_label = label("")
        self.canvas.cursor_mm.connect(self.cursor_label.setText)
        self.statusBar().addPermanentWidget(self.cursor_label)
        body, root = panel("body", 0, 0)
        self.setCentralWidget(body)
        top, tools = panel("banner", 12, 9, True)
        tools.addWidget(label("  HTRBench", "brand"))
        from . import __version__

        tools.addWidget(label("  /   熱電解析     " + __version__, "sub"))
        tools.addStretch()
        for s, fn in [
            ("新規", lambda: self.replace_project(Project())),
            ("開く", self.open_project),
            ("保存", self.save_project),
            ("デモを読み込む", lambda: self.replace_project(demo())),
            ("TP デモ", self.training),
            ("レポート出力", self.export),
        ]:
            tools.addWidget(self.button(s, fn))
        root.addWidget(top)
        content, area = panel("body", 10, 10, True)
        root.addWidget(content, 1)
        side, bar = panel()
        side.setFixedWidth(210)
        area.addWidget(side)
        bar.addWidget(label("試料    /    比較対象", "section"))
        self.samples = QListWidget()
        self.samples.currentRowChanged.connect(self.select)
        self.samples.itemChanged.connect(self.selection)
        bar.addWidget(self.samples, 1)
        row(
            bar,
            self.button("＋ 追加", self.add_item, True),
            self.button("複製", self.duplicate),
        )
        row(
            bar,
            self.button("名前変更", self.rename),
            self.button("削除", self.delete_item),
        )
        bar.addSpacing(8)
        bar.addWidget(label("レイヤー", "section"))
        self.layers = {}
        for k, s, on in [
            ("photo", "写真", 1),
            ("mask", "配線マスク", 1),
            ("wire", "発熱線", 1),
            ("cold", "非発熱部", 1),
            ("nodes", "端点・分岐点", 0),
            ("heat", "熱拡散マップ", 0),
            ("axes", "物理基準軸", 1),
            ("plates", "銅板 ROI", 1),
            ("grid", "10 mm グリッド", 0),
            ("dims", "寸法線", 1),
        ]:
            ck = checked(s, bool(on))
            self.layers[k] = ck
            ck.clicked.connect(lambda: self.safe(self.refresh))
            bar.addWidget(ck)
        bar.addWidget(
            label(
                "ホイールで拡大・縮小\nShift＋ドラッグで移動\nEsc で操作を終了", "hint"
            )
        )
        main, center = panel("panel", 5, 3)
        area.addWidget(main, 1)
        self.tabs = QTabBar()
        for name in ["01  校正", "02  配線抽出", "03  解析", "04  比較", "05  TP 試験"]:
            self.tabs.addTab(name)
        row(
            center,
            self.tabs,
            None,
            self.button("全体表示", self.canvas.fit),
            self.button("操作終了", self.cancel),
        )
        self.hint = label("", "hint")
        center.addWidget(self.hint)
        split = QSplitter(Qt.Orientation.Vertical)
        upper = QSplitter()
        upper.addWidget(self.canvas)
        self.pages = QStackedWidget()
        self.pages.setMinimumWidth(380)
        self.pages.setMaximumWidth(475)
        for build in [
            self.calibration_ui,
            self.extraction_ui,
            self.analysis_ui,
            self.compare_ui,
            self.tp_ui,
        ]:
            tab, controls = panel()
            build(controls)
            controls.addStretch()
            self.pages.addWidget(scroll(tab))
        upper.addWidget(self.pages)
        upper.setSizes([850, 407])
        upper.setStretchFactor(0, 1)
        self.upper = upper
        self.plot = QSvgWidget()
        self.plot.setMinimumSize(100, 120)
        self.results = table()
        bottom = QSplitter()
        bottom.addWidget(self.plot)
        bottom.addWidget(self.results)
        bottom.setSizes([580, 610])
        self.bottom = bottom
        split.addWidget(upper)
        split.addWidget(bottom)
        split.setSizes([610, 215])
        split.setStretchFactor(0, 1)
        self.split = split
        center.addWidget(split, 1)
        self.tabs.currentChanged.connect(lambda idx: self.safe(self.change_tab, idx))
        for key, fn in [
            ("Esc", self.cancel),
            ("Ctrl+S", self.save_project),
            ("Ctrl+Z", self.undo),
            ("Ctrl+Y", self.redo),
            ("1", lambda: self.brushmode.setCurrentIndex(1)),
            ("2", lambda: self.brushmode.setCurrentIndex(3)),
            ("Tab", lambda: self.layers["mask"].click()),
        ]:
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(partial(self.safe, fn))
            if key in ("1", "2", "Tab"):
                self.brush_keys = getattr(self, "brush_keys", []) + [sc]
        self.bind(project or Project([Item()]))

    def button(self, title, fn, go=False):
        return btn(title, partial(self.safe, fn), go)

    def safe(self, fn, *args):
        if self.busy:
            return
        try:
            return fn(*args)
        except Exception as e:  # noqa: BLE001 - Qt callback boundary, preserve traceback
            traceback.print_exc()
            self.busy = False
            self.statusBar().showMessage(str(e))
            if not self.silent and QApplication.platformName() != "offscreen":
                QMessageBox.warning(self, "入力を確認してください", str(e))

    @property
    def page(self):
        return self.tabs.currentIndex()

    @property
    def item(self):
        return self.project.items[self.index]

    def bind(self, project):
        self.project = project
        self.run_select.setCurrentIndex(0)
        self.tp_mode.setCurrentIndex(0)
        self.meter.clear()
        self.rt_est.setChecked(False)
        for z in [self.notes, self.control, self.mount, self.stop_reason]:
            z.clear()
        if not project.items:
            project.items.append(Item())
        self.tabs.blockSignals(True)
        self.tabs.setCurrentIndex(0)
        self.tabs.blockSignals(False)
        self.list_items(0)
        self.saved = storage.fingerprint(self.project)

    def leave_project(self):
        if self.silent or self.saved == storage.fingerprint(self.project):
            return True
        button = QMessageBox.StandardButton
        choice = QMessageBox.question(
            self,
            "未保存の変更",
            "現在のプロジェクトを保存しますか？",
            button.Save | button.Discard | button.Cancel,
            button.Save,
        )
        return choice == button.Discard or (
            choice == button.Save and self.safe(self.save_project)
        )

    def closeEvent(self, event):
        if not self.leave_project():
            event.ignore()
        else:
            event.accept()

    def replace_project(self, project):
        if self.leave_project():
            self.bind(project)

    def training(self):
        from .example import training

        if self.leave_project():
            self.bind(training())
            self.tabs.setCurrentIndex(4)
            self.run_select.setCurrentIndex(1)
            self.view_record()

    def list_items(self, i):
        self.busy = True
        self.samples.clear()
        for item in self.project.items:
            line = QListWidgetItem(item.name)
            line.setCheckState(
                Qt.CheckState.Checked if item.selected else Qt.CheckState.Unchecked
            )
            line.setSizeHint(line.sizeHint().expandedTo(self.samples.sizeHint() / 10))
            self.samples.addItem(line)
        self.samples.setCurrentRow(i)
        self.busy = False
        self.select(i)

    def selection(self, line):
        if not self.busy:
            self.project.items[self.samples.row(line)].selected = (
                line.checkState() == Qt.CheckState.Checked
            )
            if self.page == 3:
                self.safe(self.refresh)

    def select(self, i):
        if self.busy or i < 0:
            return
        self.index = i
        self.sync_source.setCurrentIndex(0)
        self.sync_offset.setValue(0)
        self.sync_event.clear()
        self.meter.clear()
        self.rt_est.setChecked(False)
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.pending = {}
        self.cal_view.setCurrentIndex(int(self.item.image is not None))
        self.safe(self.change_tab, self.page)

    def change_tab(self, idx):
        self.canvas.rotation = 0
        self.pages.setCurrentIndex(idx)
        self.bottom.setVisible(idx >= 2)
        for sc in self.brush_keys:
            sc.setEnabled(idx == 1)
        self.tool = ""
        self.drag = None
        self.points = []
        self.canvas.fitting = True
        self.sync_fields()
        if idx in (2, 4) and self.item.dirty:
            self.item.rebuild()
        if idx == 3:
            for i in self.project.items:
                if i.selected and i.dirty:
                    i.rebuild()
        self.refresh()

    def add_item(self):
        self.project.items.append(Item("HTR " + str(len(self.project.items) + 1)))
        self.list_items(len(self.project.items) - 1)
        self.tabs.setCurrentIndex(0)

    def duplicate(self):
        self.project.items.append(self.item.clone())
        self.list_items(len(self.project.items) - 1)

    def rename(self):
        s, ok = QInputDialog.getText(self, "名前変更", "試料名", text=self.item.name)
        if ok and s.strip():
            self.item.name = s.strip()
            self.list_items(self.index)

    def delete_item(self):
        if (
            QMessageBox.question(self, "削除", self.item.name + " を削除しますか？")
            == QMessageBox.StandardButton.Yes
        ):
            self.project.items.pop(self.index)
            if not self.project.items:
                self.project.items.append(Item())
            self.list_items(0)

    def open_project(self):
        path = QFileDialog.getOpenFileName(
            self, "プロジェクト", "", "HTRBench (*.htr exchange.json)"
        )[0]
        if path:
            self.replace_project(storage.load(path))

    def save_project(self):
        path = QFileDialog.getSaveFileName(
            self, "保存", "project.htr", "HTRBench (*.htr)"
        )[0]
        if path:
            for item in self.project.items:
                if item.dirty:
                    item.rebuild()
            storage.save(self.project, path)
            self.saved = storage.fingerprint(self.project)
            self.refresh()
            self.statusBar().showMessage("保存しました   " + path)
            return True

    def export(self):
        folder = QFileDialog.getExistingDirectory(self, "レポート出力先")
        if folder:
            if self.page == 4:
                trial.export_trials(self.item, folder)
                if self.tp_mode.currentIndex() < 2:
                    self.render_tp(str(Path(folder) / "TP_layout.png"))
            else:
                reports.export(self.project, folder)
            self.statusBar().showMessage("出力しました   " + folder)

    def calibration_ui(self, l):
        l.addWidget(label("写真と載体", "section"))
        l.addWidget(self.button("写真を読み込む", self.open_photo, True))
        l.addWidget(
            self.button("範囲を切り出して部分試料を作成", lambda: self.start("crop"))
        )
        row(
            l,
            self.button("自動検出", self.detect),
            self.button("手動で輪郭を描く", lambda: self.start("carrier")),
        )
        self.cal_view = combo(["元画像", "正射画像"])
        self.cal_view.activated.connect(lambda: self.safe(self.refresh))
        self.scale = number(4, 0.01, 100, 3)
        row(l, self.cal_view, "px/mm", self.scale)
        self.cal_status = label("未校正", "result")
        l.addWidget(self.cal_status)
        l.addWidget(label("距離による尺度校正", "section"))
        self.dist = [number(0, 0) for _ in range(2)]
        row(l, "基準 1", self.dist[0], "2", self.dist[1], "mm")
        self.scale_btn = self.button("尺度を適用", lambda: self.apply_cal(False))
        self.scale_btn.setEnabled(False)
        row(l, self.button("4 端点を指定", lambda: self.start("refs")), self.scale_btn)
        l.addWidget(label("既知矩形による透視補正", "section"))
        self.size_fields = [number(0, 0) for _ in range(2)]
        row(l, "幅", self.size_fields[0], "高さ", self.size_fields[1], "mm")
        self.reproject = checked("再校正時に配線・銅板・共通 ROI を再投影", False)
        l.addWidget(self.reproject)
        self.project_btn = self.button("透視補正", lambda: self.apply_cal(True), True)
        self.project_btn.setEnabled(False)
        row(
            l,
            self.button("四隅を指定", lambda: self.start("corners")),
            self.project_btn,
        )
        for field in self.dist + self.size_fields:
            field.valueChanged.connect(self.actions)
        l.addWidget(
            label(
                "異形の外周ではなく、実寸の分かる矩形を左上 → 右上 → 右下 → 左下の順に指定します。",
                "hint",
            )
        )
        l.addWidget(self.button("原点と X 軸を指定", lambda: self.start("datum")))
        l.addWidget(
            label(
                "再投影を選ばずに再校正すると配線と配置が消えます。再投影後は分岐・板位置を再確認してください。",
                "hint",
            )
        )

    def actions(self):
        self.scale_btn.setEnabled(
            "refs" in self.pending and all(z.value() > 0 for z in self.dist)
        )
        self.project_btn.setEnabled(
            "corners" in self.pending and all(z.value() > 0 for z in self.size_fields)
        )

    def open_photo(self):
        path = QFileDialog.getOpenFileName(
            self, "写真", "", "写真 (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)"
        )[0]
        if path:
            it = Item(Path(path).stem, raw=vision.read_image(path))
            try:
                it.raw_mask = vision.carrier(it.raw)
            except ValueError:
                pass
            if self.item.raw is not None or self.item.log:
                self.project.items.append(it)
            else:
                self.project.items[self.index] = it
            self.list_items(
                next(j for j, v in enumerate(self.project.items) if v is it)
            )

    def detect(self):
        check(self.item.raw is not None, "写真を読み込んでください")
        self.set_carrier(vision.carrier(self.item.raw))

    def set_carrier(self, mask):
        it = self.item
        if it.image is not None:
            if (
                it.cal.matrix is not None
                and it.cal.method in ("scale", "projective")
                and not "outputOffsetPx" in it.cal.refs
            ):
                it.carrier = (
                    cv.warpPerspective(
                        mask.astype("uint8"),
                        np.asarray(it.cal.matrix),
                        it.image.shape[1::-1],
                        flags=cv.INTER_NEAREST,
                    )
                    > 0
                )
            elif it.raw.shape == it.image.shape and it.cal.matrix is None:
                it.carrier = mask.copy()
            else:
                raise ValueError("変換済みの MATLAB 工程です。再校正してください")
        it.raw_mask = mask
        it.revision += 1
        self.refresh()

    def apply_cal(self, projective):
        pts = self.pending.get("corners" if projective else "refs")
        check(pts is not None, "先に基準点を指定してください")
        dist = [x.value() for x in self.dist]
        checkref = (
            (self.pending["refs"], dist)
            if projective and "refs" in self.pending
            else None
        )
        self.project.roi = vision.rectify(
            self.item,
            self.scale.value(),
            pts,
            [x.value() for x in self.size_fields] if projective else dist,
            projective,
            checkref,
            retain=self.reproject.isChecked(),
            roi=self.project.roi,
        )
        self.cal_view.setCurrentIndex(1)
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.change_tab(0)
        if (self.item.cal.error or 0) > 5 and not self.silent:
            QMessageBox.warning(
                self,
                "校正精度",
                "基準線の誤差が 5% を超えています。再指定してください。",
            )

    def extraction_ui(self, l):
        l.addWidget(label("抽出パラメータ", "section"))
        self.channel = combo(["gray", "R", "G", "B", "L", "a", "b"])
        self.width_px = number(5, 2, 12, 0)
        self.threshold = number(0.55, 0.2, 0.9)
        self.structure = number(1, 0.2, 3)
        self.flat = checked("照明むらを補正", False)
        row(l, "色", self.channel, "線幅 px", self.width_px)
        row(l, "感度", self.structure, "しきい値", self.threshold)
        l.addWidget(self.flat)
        l.addWidget(self.button("ヘッセ行列で発熱線を抽出", self.extract, True))
        row(
            l, self.button("ONNX", self.onnx), self.button("学習用パッチ", self.patches)
        )
        l.addWidget(label("マスクの補正", "section"))
        self.brushmode = combo(
            ["移動", "線を追加", "線を消去", "非発熱部を指定", "指定解除"]
        )
        self.radius = number(4, 1, 30, 0)
        row(l, self.brushmode, "半径 px", self.radius)
        self.brushmode.currentIndexChanged.connect(
            lambda: self.safe(self.refresh) if self.page == 1 else None
        )
        row(l, self.button("元に戻す", self.undo), self.button("やり直す", self.redo))
        l.addWidget(
            label(
                "1 追加   /   2 非発熱   /   右クリック 消去\nTab でマスク表示を切替。非発熱指定が過半数の辺は全体が除外されます。",
                "hint",
            )
        )
        l.addWidget(self.button("配線トポロジーを作成", self.rebuild, True))
        self.complete = checked("全回路を確認済み", False)
        self.complete.clicked.connect(
            lambda state: setattr(self.item, "complete", state)
        )
        l.addWidget(self.complete)
        l.addWidget(
            label(
                "写真の一部だけを抽出した場合はチェックを外します。線長と温度応答は確認できます。",
                "hint",
            )
        )

    def extract(self):
        it = self.item
        check(it.image is not None, "先に校正してください")
        mask = vision.extract(
            it.image,
            int(self.width_px.value()),
            self.threshold.value(),
            self.structure.value(),
            self.channel.currentText(),
            self.flat.isChecked(),
            it.carrier,
        )
        self.remember()
        it.edit(mask, it.cold)
        self.refresh()

    def onnx(self):
        check(self.item.image is not None, "先に校正してください")
        path = QFileDialog.getOpenFileName(self, "モデル", "", "ONNX (*.onnx)")[0]
        if path:
            mask = vision.onnx(self.item.image, path)
            self.remember()
            self.item.edit(mask)
            self.refresh()

    def patches(self):
        path = QFileDialog.getExistingDirectory(self, "学習用パッチ")
        if path:
            n = vision.patches(self.item, path)
            self.statusBar().showMessage(f"{n} 組を保存しました")

    def rebuild(self):
        self.item.rebuild()
        self.refresh()

    def analysis_ui(self, l):
        l.addWidget(label("銅板 ROI    /    mm", "section"))
        self.shape = combo(["長方形", "円形", "多角形"])
        self.roi_fields = [number(0) for _ in range(5)]
        x, y, w, h, a = self.roi_fields
        row(l, self.shape, "角度 °", a)
        row(l, "X", x, "Y", y)
        row(l, "幅", w, "高さ", h)
        row(
            l,
            self.button("多角形を描く", lambda: self.start("polygon")),
            self.button("位置・寸法を適用", self.set_roi, True),
        )
        l.addWidget(label("回路と熱伝達", "section"))
        self.elec = [number(0, prec=5) for _ in range(6)]
        v, p, coeff, duty, sigma, eta = self.elec
        row(l, "V", v, "P20 W", p)
        row(l, "α /°C", coeff, "PWM", duty)
        row(l, "σ mm", sigma, "η", eta)
        self.topology = combo(["直列", "並列"])
        self.rt = combo(["線形", "多項式", "実測表"])
        row(l, self.topology, self.rt, self.button("適用", self.apply_elec, True))
        row(
            l,
            self.button("分岐設定", self.branch),
            self.button("係数", self.poly),
            self.button("R(T) CSV", self.import_rt),
        )
        row(
            l,
            self.button("ロガー CSV", self.single_log),
            self.button("銅板の熱特性", self.copper),
        )
        self.kpi = label("", "result")
        l.addWidget(self.kpi)
        self.analysis_chart = combo(
            ["温度と局所電力", "時刻と局所電力", "時刻と積算電力量", "銅板吸熱率"]
        )
        self.analysis_chart.activated.connect(lambda: self.safe(self.update_analysis))
        l.addWidget(self.analysis_chart)

    def set_roi(self):
        x, y, w, h, a = [v.value() for v in self.roi_fields]
        shape = ["rect", "circle", "poly"][self.shape.currentIndex()]
        q = self.project.roi
        if shape == "poly":
            check(q.shape == "poly", "多角形を描いてください")
            q = replace(q.resized((w, h)), center=(x, y), angle=a)
        else:
            q = ROI(q.name, (x, y), (w, h), a, shape, rings=q.rings)
        self.project.roi = q
        self.refresh()

    def apply_elec(self):
        v, p, coeff, duty, sigma, eta = [z.value() for z in self.elec]
        c = replace(
            self.item.circuit,
            voltage=v,
            watts=p,
            coefficient=coeff,
            duty=duty,
            topology=("series", "parallel")[self.topology.currentIndex()],
            mode=("linear", "poly", "table")[self.rt.currentIndex()],
        )
        th = replace(self.item.thermal, sigma=sigma, eta=eta)
        self.item.circuit, self.item.thermal = c, th
        self.refresh()

    def poly(self):
        s, ok = QInputDialog.getText(
            self,
            "多項式",
            "係数 a1, a2, ...",
            text=", ".join(map(str, self.item.circuit.poly)),
        )
        if ok:
            check(numbers(s), "係数が必要です")
            self.item.circuit = replace(self.item.circuit, mode="poly", poly=numbers(s))
            self.change_tab(2)

    def branch(self):
        from PySide6.QtWidgets import QDialog, QDialogButtonBox

        it = self.item
        check(it.edges, "配線を解析してください")
        d = QDialog(self)
        d.setWindowTitle("分岐抵抗と発熱区間")
        d.resize(560, 450)
        l = QVBoxLayout(d)
        t = table()
        put(
            t,
            ["辺", "長さ mm", "分岐 ID", "発熱線  1 / 0"],
            [[j, e.length, e.branch, int(e.hot)] for j, e in enumerate(it.edges, 1)],
        )
        t.setEditTriggers(t.EditTrigger.DoubleClicked | t.EditTrigger.EditKeyPressed)
        for j in range(t.rowCount()):
            for k in (0, 1):
                t.item(j, k).setFlags(
                    t.item(j, k).flags() & ~Qt.ItemFlag.ItemIsEditable
                )
        l.addWidget(t)
        r = QLineEdit(", ".join(map(str, it.circuit.branches)))
        row(l, "並列抵抗 Ω  (ID 昇順)", r)
        ref = number(it.circuit.reference or 0, 0, 100000, 6)
        row(l, "全体 R20 Ω  (0 = 定格値から算出)", ref)
        drives = QLineEdit(", ".join(map(str, it.circuit.drives)))
        row(l, "評価電圧 V", drives)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        l.addWidget(buttons)
        if d.exec():
            edges = []
            for j, e in enumerate(it.edges):
                hot = int(t.item(j, 3).text())
                check(hot in (0, 1), "発熱線は 1 または 0")
                edges.append(replace(e, branch=int(t.item(j, 2).text()), hot=bool(hot)))
            branches = numbers(r.text())
            check(
                not branches
                or len(branches) == len({e.branch for e in edges if e.hot}),
                "分岐数を確認してください",
            )
            check(numbers(drives.text()), "評価電圧が必要です")
            it.circuit = replace(
                it.circuit,
                branches=branches,
                reference=ref.value() or None,
                drives=numbers(drives.text()),
            )
            it.edges = edges
            it.revision += 1
            self.refresh()

    def import_rt(self):
        path = QFileDialog.getOpenFileName(self, "R(T)", "", "CSV (*.csv)")[0]
        if path:
            _, rows = logger.read_csv(path)
            self.item.circuit = replace(
                self.item.circuit,
                mode="table",
                temperatures=[float(r[0]) for r in rows],
                resistances=[float(r[1]) for r in rows],
            )
            self.change_tab(2)

    def single_log(self):
        path = QFileDialog.getOpenFileName(self, "ロガー", "", "CSV (*.csv)")[0]
        if path:
            d = Mapping(path, parent=self)
            if d.exec():
                self.item.log = d.log
                self.refresh()

    def copper(self):
        th = self.item.thermal
        s, ok = QInputDialog.getText(
            self,
            "銅板",
            "質量 kg, 比熱 J/(kg·K), 放熱抵抗 K/W",
            text=f"{th.mass or 0}, {th.cp}, {th.loss or 0}",
        )
        if ok:
            mass, cp, loss = numbers(s)
            self.item.thermal = replace(th, mass=mass, cp=cp, loss=loss)
            self.item.log.pop("unassigned", None)
            self.refresh()

    def compare_ui(self, l):
        l.addWidget(label("比較条件", "section"))
        self.mode = combo(["定格 (20°C)", "総出力を一致", "入力エネルギーを一致"])
        self.power = number(60, 0.001, 100000, 3)
        self.end = number(0, 0)
        self.baseline = combo([])
        self.domain = combo(["P(T)", "P(t)"])
        l.addWidget(self.mode)
        row(l, "基準出力 W", self.power)
        row(l, "終了時間 s  (0 = 自動)", self.end)
        row(l, "基準 HTR", self.baseline)
        row(l, self.domain, self.button("比較を更新", self.apply_compare, True))
        l.addWidget(
            label(
                "左のチェックで試料を選択します。基準比は P_ROI から算出。実測の銅板吸熱率は拡大・縮小しません。",
                "hint",
            )
        )
        l.addWidget(self.button("レポート一式を出力", self.export))

    def apply_compare(self):
        self.project.mode = MODES[self.mode.currentIndex()]
        self.project.reference = self.power.value()
        self.project.end = self.end.value() or None
        self.refresh()

    def sync_roi(self):
        q = self.project.roi
        self.shape.setCurrentIndex(["rect", "circle", "poly"].index(q.shape))
        for v, x in zip(self.roi_fields, [*q.center, *q.size, q.angle]):
            v.setValue(x)

    def sync_fields(self):
        it = self.item
        self.reproject.setEnabled(bool(it.cal.method))
        if not it.cal.method:
            self.reproject.setChecked(False)
        self.scale.setValue(it.cal.scale)
        for f in self.dist + self.size_fields:
            f.setValue(0)
        if "dimensions" in it.cal.refs:
            for f, n in zip(
                self.dist if it.cal.method == "scale" else self.size_fields,
                it.cal.refs["dimensions"],
            ):
                f.setValue(n)
        self.complete.setChecked(it.complete)
        self.complete.setEnabled(not it.crop)
        self.sync_roi()
        c = it.circuit
        for v, x in zip(
            self.elec,
            [
                c.voltage,
                c.watts,
                c.coefficient,
                c.duty,
                it.thermal.sigma,
                it.thermal.eta,
            ],
        ):
            v.setValue(x)
        self.rt.setCurrentIndex(["linear", "poly", "table"].index(c.mode))
        self.topology.setCurrentIndex(int(c.topology == "parallel"))
        self.mode.setCurrentIndex(MODES.index(self.project.mode))
        self.power.setValue(self.project.reference)
        self.end.setValue(self.project.end or 0)
        self.sync_tp()

    def show_plot(self, plot):
        self.plot.setVisible(bool(plot))
        self.plot.load(
            QByteArray(
                (
                    plot[0] if plot else '<svg xmlns="http://www.w3.org/2000/svg"/>'
                ).encode()
            )
        )

    def update_analysis(self, preview=False):
        q = self.project.roi
        if self.analysis is None:
            self.kpi.setText("発熱線を抽出してください")
            return
        row_data = self.analysis.evaluate(q, preview)

        def value(key):
            x = row_data.get(key)
            return "—" if x is None else f"{x:.2f}"

        self.kpi.setText(
            f"L  {value('L_ROI_mm')} mm   ·   P_ROI  {value('P_ROI_W')} W\n"
            f"P_diffused  {value('P_diffused_W')} W   ·   Q_Cu  {value('Q_Cu_W')} W"
            + (
                "\n銅板温度と熱特性を指定してください"
                if row_data.get("Q_Cu_W") is None and not preview
                else ""
            )
        )
        if preview:
            return
        self.sync_roi()
        put(self.results, ["指標", "値"], list(row_data.items()))
        if not self.analysis.state:
            self.show_plot(None)
            self.hint.setText("局所配線のみ  /  全体電力の配分は無効です")
            return
        curves, series = self.analysis.curves(q)
        mode = self.analysis_chart.currentIndex()
        plot = None
        if mode == 0:
            colors = ["#0879ba", "#dc7038", "#078475", "#8465be"]
            plot = reports.chart(
                [
                    (f"{v:g} V", colors[j % 4], np.c_[physics.TEMPS, curves[j]])
                    for j, v in enumerate(self.item.circuit.drives)
                ],
                "T (°C)",
                "P_ROI (W)",
            )
        elif mode == 3:
            cu = physics.copper(self.item.log, self.item.thermal)
            if cu is not None:
                plot = reports.chart(
                    [("Q_Cu", "#00786b", np.c_[self.item.log["t"], cu])],
                    "t (s)",
                    "Q_Cu (W)",
                )
        elif series:
            k = "P_ROI_W" if mode == 1 else "E_ROI_J"
            plot = reports.chart(
                [(series["source"], "#00786b", np.c_[series["t"], series[k]])],
                "t (s)",
                k,
            )
        self.show_plot(plot)

    def comparison(self):
        from PySide6.QtSvg import QSvgRenderer
        from PySide6.QtSvgWidgets import QGraphicsSvgItem

        items = [i for i in self.project.items if i.selected]
        previous = self.baseline.currentText()
        self.baseline.clear()
        self.baseline.addItems([i.name for i in items])
        self.baseline.setCurrentText(previous)
        self.canvas.base(None, reset=True)
        self.canvas.scene().clear()
        self.canvas.dynamic = []
        if not items or not all(i.edges and i.complete for i in items):
            self.canvas.label(
                [400, 300], "比較する全試料の配線と全回路を確認してください"
            )
            return
        res = physics.compare(self.project)
        geo, plot = reports.plots(
            items, self.project.roi, res, "T" if not self.domain.currentIndex() else "t"
        )
        self.renderer = QSvgRenderer(QByteArray(geo[0].encode()))
        obj = QGraphicsSvgItem()
        obj.setSharedRenderer(self.renderer)
        self.canvas.scene().addItem(obj)
        self.canvas.setSceneRect(obj.boundingRect())
        self.canvas.fit()
        self.show_plot(plot)
        rows = [r[0] for r in res]
        ref = rows[self.baseline.currentIndex()]["P_ROI_W"]
        keys = ["HTR", "P_ROI_W", "基準比", "P_diffused_W", "Q_Cu_W", "L_ROI_mm"]
        for r in rows:
            r["基準比"] = f"{100 * (r['P_ROI_W'] / ref - 1):+.1f}%" if ref else None
        keys.extend(k for k in rows[0] if k not in keys)
        keys = [k for k in keys if any(r[k] is not None for r in rows)]
        put(self.results, keys, [[r[k] for k in keys] for r in rows])

    def enabled(self, k):
        return self.layers[k].isChecked()

    def refresh(self):
        if self.busy:
            return
        it = self.display_item()
        self.complete.setChecked(it.complete)
        self.actions()
        self.analysis = None
        self.drag = None
        self.canvas.tracking = bool(
            self.tool
            or self.page in (2, 4)
            or (self.page == 1 and self.brushmode.currentIndex())
        )
        self.canvas.setDragMode(
            self.canvas.DragMode.NoDrag
            if self.canvas.tracking
            else self.canvas.DragMode.ScrollHandDrag
        )
        self.hint.setText(
            self.tip()
            if self.tool
            else [
                "載体を確認し、基準線 2 本または既知矩形で校正します。",
                "赤い領域を確認し、画筆で補正してから配線を解析します。",
                "銅板をドラッグして移動。右下の角でサイズ変更、Ctrl＋ドラッグで回転。",
                "同一の物理座標で比較します。数値の変更後は「比較を更新」。",
                "銅板を選んで移動。Shift＋ドラッグで写真を移動。寸法は実寸、配置は候補です。",
            ][self.page]
        )
        self.results.setRowCount(0)
        self.show_plot(None)
        total = sum(e.length for e in it.edges if e.hot)
        msg = f"{1 / it.cal.scale:.3f} mm/px" if it.cal.method else "未校正"
        if it.cal.error is not None:
            msg += f"   基準誤差 {it.cal.error:.2f}%"
        self.statusBar().showMessage(
            f"  {it.name}    •    {msg}    •    発熱線 {total:.1f} mm   端点 {it.counts[0]}   分岐 {it.counts[1]}"
            + ("   再解析待ち" if it.dirty else "")
        )
        if self.page == 3:
            self.comparison()
            return
        raw = self.page == 0 and (not self.cal_view.currentIndex() or it.image is None)
        image = it.raw if raw else it.image
        self.cal_status.setText(msg)
        self.kpi.setText("校正または配線抽出が必要です")
        if image is None:
            self.canvas.base(None)
            if self.page == 4:
                self.tp_empty()
            return
        if self.page == 2 and any(e.hot for e in it.edges):
            self.analysis = physics.Analysis(it)
        bg = image.copy() if self.enabled("photo") else np.full_like(image, 232)
        if self.page == 1 and self.enabled("mask") and it.wire is not None:
            bg[it.wire] = [221, 70, 58]
            if self.enabled("cold") and it.cold is not None:
                bg[it.cold] = [105, 119, 130]
        if self.enabled("heat") and self.analysis and self.analysis.state:
            heat = self.analysis.heat
            idx = (255 * heat / max(heat.max(), 1e-15)).astype(np.uint8)
            pixels = self.analysis.xy[0, 0] + np.array([[0, 0], [1, 0], [0, 1]])
            mat = cv.getAffineTransform(
                np.float32([[0, 0], [1, 0], [0, 1]]), np.float32(it.cal.px(pixels) - 1)
            )
            values = cv.warpAffine(idx, mat, bg.shape[1::-1])
            bg = cv.addWeighted(
                bg, 0.6, cv.applyColorMap(values, cv.COLORMAP_HOT)[:, :, ::-1], 0.4, 0
            )
        self.canvas.base(bg, None if raw else it.cal, 85 if self.page == 4 else 15)
        self.vectors()
        if self.page == 2:
            self.update_analysis()
        elif self.page == 4:
            self.tp_update()

    def vectors(self):
        cvw = self.canvas
        cvw.clear_vectors()
        it = self.display_item()
        if self.page == 0:
            mask = it.carrier if cvw.cal else it.raw_mask
            if mask is not None and mask.any():
                outlines, _ = cv.findContours(
                    mask.astype("uint8"), cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE
                )
                for contour in outlines:
                    cvw.stroke(contour[:, 0] + 0.5, "#00ad64", 2, True)
                if it.cal.method and it.carrier is not None and it.carrier.any():
                    _, _, w, h = cv.boundingRect(it.carrier.astype("uint8"))
                    kind = "部分" if it.crop else "載体"
                    self.cal_status.setText(
                        self.cal_status.text().split("\n")[0]
                        + f"\n{kind}  {w / it.cal.scale:.1f} × {h / it.cal.scale:.1f} mm"
                    )
            if cvw.cal is None:
                for k, pts in self.pending.items():
                    if k == "corners":
                        cvw.stroke(cvw.xy(pts), "#f89816", 2, True)
                    elif k == "refs":
                        cvw.stroke(cvw.xy(pts[:2]), "#00badd", 2)
                        cvw.stroke(cvw.xy(pts[2:]), "#ed4b86", 2)
        if cvw.cal is None:
            return
        if self.enabled("wire") and self.page != 0:
            for e in it.edges:
                if e.hot or self.enabled("cold"):
                    cvw.stroke(cvw.xy(e.points), "#0085b9" if e.hot else "#87888c", 1.6)
        if self.enabled("nodes"):
            nodes = {}
            for e in it.edges:
                if np.allclose(e.points[0], e.points[-1]):
                    continue
                for p in e.points[[0, -1]]:
                    key = tuple(np.round(p, 4))
                    nodes[key] = nodes.get(key, 0) + 1
            for p, n in nodes.items():
                if n != 2:
                    cvw.label(cvw.xy(p), str(n), "#bf2063" if n == 1 else "#6536c7", 10)
        if self.enabled("axes"):
            for p, col in [([30, 0], "#d97908"), ([0, 30], "#058bd3")]:
                cvw.stroke(cvw.xy([[0, 0], p]), col, 2)
            s = it.cal.scale
            h, w = it.image.shape[:2]
            target = w * 0.18 / s
            base = 10 ** math.floor(math.log10(target))
            size = max(z * base for z in [1, 2, 5, 10] if z * base <= target)
            cvw.stroke(
                [[w * 0.94 - size * s, h * 0.94], [w * 0.94, h * 0.94]], "#142e44", 4
            )
            cvw.label(
                [w * 0.94 - size * s / 2, h * 0.94 - 15 * cvw.unit],
                f"{size:g} mm",
                size=10,
            )
        if self.page == 2 and self.enabled("plates") and self.tool != "polygon":
            cvw.plates([self.project.roi], 0)
        if self.page == 4:
            self.tp_vectors()
