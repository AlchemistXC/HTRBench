"""Shared Japanese desktop controls and import preview."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import logger

STYLE = """
QWidget {color:#18354a;font-family:'Yu Gothic UI','Meiryo',sans-serif;font-size:13px;}
QMainWindow, QWidget#body {background:#eef3f6;}
QFrame#panel,QWidget#panel,QScrollArea {background:white;border:none;border-radius:7px;}
QWidget#banner {background:#112f43;border-radius:0;}
QLabel#brand {font-size:21px;color:white;font-weight:700;}
QLabel#sub {color:#b8dbde;font-size:12px;}
QLabel#section {color:#00756e;font-size:13px;font-weight:700;padding-top:6px;}
QLabel#hint {color:#536d7b;font-size:12px;padding:5px 0;}
QLabel#result {background:#e2f3ef;border-radius:5px;color:#046b63;font-weight:700;padding:9px;}
QPushButton {padding:5px 9px;border:1px solid #c9d7df;border-radius:5px;background:white;font-weight:600;}
QPushButton:hover {background:#dceff4;border-color:#55a7ac;}
QPushButton:disabled {color:#89a1ae;background:#eef2f4;}
QPushButton#go {background:#00796e;color:white;border-color:#00796e;}
QPushButton#go:hover {background:#02635d;}
QPushButton#go:disabled {background:#e3ebef;color:#657c8a;border-color:#d3e0e7;}
QWidget#banner QPushButton {background:#21465a;color:white;border-color:#426478;padding:6px 12px;}
QWidget#banner QPushButton:hover {background:#335f74;}
QLineEdit,QDoubleSpinBox,QComboBox {background:#f8fbfc;border:1px solid #cad9e0;border-radius:4px;padding:4px 5px;min-height:20px;}
QDoubleSpinBox:focus,QLineEdit:focus {border-color:#03847c;}
QTableWidget,QListWidget {border:1px solid #dae4e8;gridline-color:#edf2f4;background:white;alternate-background-color:#f5f9fa;selection-background-color:#d3eee9;selection-color:#0d4c49;}
QHeaderView::section {padding:5px;border:none;background:#e4edf1;color:#365566;font-weight:600;}
QSplitter::handle {background:#e5edf1;}
QTabBar {background:white;}
QTabBar::tab {padding:10px 17px;color:#18354a;background:#f8fbfc;border-bottom:3px solid #e4edf1;font-weight:600;}
QTabBar::tab:selected {border-bottom-color:#00857a;color:#007268;background:#fff;}
QTabBar::tab:hover {background:#f8fbfc;}
QGraphicsView {border:1px solid #d5e1e7;}
QCheckBox {spacing:6px;padding:3px 0;}
QScrollBar:vertical {width:11px;background:#f3f6f8;}
QScrollBar::handle:vertical {background:#b3c7d0;border-radius:5px;min-height:25px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QStatusBar {background:#14364a;color:white;}
QStatusBar QLabel {color:white;padding:3px 8px;}
QToolTip {background:white;color:#123849;}
"""


def panel(name="panel", margin=12, spacing=7, horizontal=False):
    w = QWidget()
    w.setObjectName(name)
    layout = (QHBoxLayout if horizontal else QVBoxLayout)(w)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    return w, layout


def label(s, name=""):
    v = QLabel(s)
    v.setObjectName(name)
    v.setWordWrap(name in ("hint", "result"))
    v.setTextFormat(Qt.TextFormat.PlainText)
    return v


def btn(s, fn, go=False):
    b = QPushButton(s)
    b.setObjectName("go" if go else "")
    b.clicked.connect(lambda checked=False: fn())
    return b


def row(parent, *widgets):
    h = QHBoxLayout()
    for w in widgets:
        if isinstance(w, str):
            w = label(w)
        if w is None:
            h.addStretch()
        else:
            h.addWidget(w)
    parent.addLayout(h)
    return h


def number(value=0, low=-100000, high=100000, prec=2):
    v = QDoubleSpinBox()
    v.setDecimals(prec)
    v.setRange(low, high)
    v.setValue(value)
    v.setKeyboardTracking(False)
    v.setMinimumWidth(62)
    v.setMinimumHeight(29)
    v.setButtonSymbols(v.ButtonSymbols.NoButtons)
    return v


def combo(items):
    v = QComboBox()
    v.addItems(items)
    v.setSizeAdjustPolicy(
        QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
    )
    v.setMinimumContentsLength(5)
    return v


def checked(name, default=True):
    v = QCheckBox(name)
    v.setChecked(default)
    return v


def table():
    t = QTableWidget()
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setAlternatingRowColors(True)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(29)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    return t


HEADINGS = {
    "run_id": "通電 ID",
    "slot": "位置",
    "plate": "板番号",
    "condition": "条件",
    "status": "状態",
    "dT_common_C": "ΔT 評価 °C",
    "dT_100_C": "ΔT 到温 °C",
    "dT_off_C": "ΔT 遮断 °C",
    "L_in_mm": "板下長 mm",
    "L_halo_mm": "周辺長 mm",
    "edge_mm": "端距離 mm",
    "gap_mm": "板間 mm",
    "risk": "要確認",
    "entries": "通過数",
    "angle_deg": "角度 °",
    "overlap_mm2": "重なり mm²",
    "outside_mm2": "範囲外 mm²",
    "plate_id": "銅板",
    "assembly": "組付",
    "revision": "版",
    "contrast": "対比",
    "round": "回",
    "column": "列",
    "mean_C": "平均 °C",
    "sd_C": "標準偏差 °C",
    "power_source": "電力の出所",
    "wireEntryCount": "通過数",
    "Scale": "倍率",
    "common_s": "評価 s",
    "delta_C": "差 °C",
    "complete_rounds": "全列のある回数",
    "paired_columns": "対の数",
    "X_mm": "X mm",
    "Y_mm": "Y mm",
}


def put(t, headers, rows, raw=False):
    t.clear()
    t.setColumnCount(len(headers))
    t.setRowCount(len(rows))
    t.setHorizontalHeaderLabels(
        headers if raw else [HEADINGS.get(k, k) for k in headers]
    )
    for k, key in enumerate(headers):
        t.horizontalHeaderItem(k).setToolTip(key)
    for j, r in enumerate(rows):
        for k, v in enumerate(r):
            msg = "—" if v is None else f"{v:.5g}" if isinstance(v, float) else str(v)
            if not raw:
                if headers[k] == "risk":
                    msg = "確認" if v else "—"
                elif isinstance(v, float) and headers[k].endswith(
                    ("_mm", "_W", "_C", "_deg")
                ):
                    msg = f"{v:.2f}"
                elif isinstance(v, float) and headers[k].endswith("_pct"):
                    msg = f"{v:.1f}%"
            t.setItem(j, k, QTableWidgetItem(msg))
    t.resizeColumnsToContents()
    t.horizontalHeader().setStretchLastSection(True)


def scroll(widget):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setWidget(widget)
    return s


class Mapping(QDialog):
    def __init__(self, path, tp=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ロガー  /  列と単位を確認")
        self.resize(870, 720)
        self.headers, self.rows = logger.read_csv(path)
        self.tp = tp
        guesses = logger.suggest(self.headers)
        layout = QVBoxLayout(self)
        layout.addWidget(
            label(
                "先頭 5 行  ・  銅板は位置ではなく実物番号に割り当てます"
                if tp
                else "先頭 5 行",
                "section",
            )
        )
        view = table()
        put(view, self.headers, self.rows[:5], raw=True)
        view.setFixedHeight(188)
        layout.addWidget(view)
        fields = {
            "t": "時間",
            "Tw": "HTR 線温",
            "Ta": "周囲温度",
            "V": "電圧",
            "I": "電流",
        }
        if tp:
            fields.update({s: "銅板 " + s for s in logger.SENSORS})
            fields.update(Power="有効電力", Wh="積算電力量")
            fields.update({"Flux" + str(i): f"熱流束 P0{i}" for i in range(1, 7)})
        else:
            fields.update(Cu="銅板温度")
        wrap, form = panel()
        self.controls = {}
        for key, name in fields.items():
            h = combo(["(なし)", *self.headers])
            u = combo(logger.units(key))
            if key in guesses:
                head, unit = guesses[key]
                h.setCurrentText(head)
                u.setCurrentText(unit)
            self.controls[key] = (h, u)
            l = label(name)
            l.setFixedWidth(130)
            u.setFixedWidth(100)
            row(form, l, h, u)
        layout.addWidget(scroll(wrap))
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.confirm)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def confirm(self):
        self.mapping = {
            k: (h.currentText(), u.currentText())
            for k, (h, u) in self.controls.items()
            if h.currentIndex() > 0
        }
        try:
            self.log = logger.convert(self.headers, self.rows, self.mapping, self.tp)
        except ValueError as e:
            QMessageBox.warning(self, "列を確認してください", str(e))
            return
        self.accept()
