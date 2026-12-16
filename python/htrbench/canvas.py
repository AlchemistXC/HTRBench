"""Layered photo view. All persisted positions live in calibrated physical coordinates."""

import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPageLayout,
    QPageSize,
    QPainter,
    QPainterPath,
    QPdfWriter,
    QPen,
    QPixmap,
    QPolygonF,
    QTransform,
)
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from .model import check, rotation

L = Qt.MouseButton.LeftButton
R = Qt.MouseButton.RightButton


def point(xy):
    return QPointF(float(xy[0]), float(xy[1]))


def pen(color, width=1, style=Qt.PenStyle.SolidLine):
    return QPen(
        QColor(color),
        float(width),
        style,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )


def rgb_image(a):
    a = np.ascontiguousarray(a, np.uint8)
    return QImage(
        a.data, a.shape[1], a.shape[0], a.strides[0], QImage.Format.Format_RGB888
    ).copy()


def path_of(pts, closed=False):
    path = QPainterPath()
    path.addPolygon(QPolygonF([point(v) for v in pts]))
    if closed:
        path.closeSubpath()
    return path


class Canvas(QGraphicsView):
    clicked = Signal(object, int)
    moved = Signal(object)
    released = Signal(object)
    cursor_mm = Signal(str)

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setBackgroundBrush(QColor("#e4ebee"))
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
        self.setMouseTracking(True)
        self.setDragMode(self.DragMode.ScrollHandDrag)
        self.hand = False
        self.cal = None
        self.fitting = True
        self.unit = 1.0
        self.dynamic = []
        self.tracking = False
        self.dim_labels = []
        self.rotation = 0.0

    def zoom(self):
        return math.hypot(self.transform().m11(), self.transform().m12())

    def orient(self, angle):
        self.rotation = float(angle)
        self.fit()

    def fit(self):
        self.fitting = True
        self.setTransform(QTransform().rotate(self.rotation))
        rect = self.transform().mapRect(self.sceneRect())
        if rect.width() > 0 and rect.height() > 0:
            ratio = max(
                0.001,
                min(
                    (self.viewport().width() - 5) / rect.width(),
                    (self.viewport().height() - 5) / rect.height(),
                ),
            )
            self.scale(ratio, ratio)
            self.centerOn(self.sceneRect().center())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fitting:
            self.fit()

    def wheelEvent(self, event):
        self.fitting = False
        factor = 1.2 if event.angleDelta().y() > 0 else 1 / 1.2
        if 0.005 < self.zoom() * factor < 80:
            self.scale(factor, factor)

    def coordinates(self, event):
        pos = self.mapToScene(event.position().toPoint())
        return np.array([pos.x(), pos.y()]) + 0.5

    def mousePressEvent(self, event):
        self.hand = event.button() == Qt.MouseButton.MiddleButton or bool(
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        )
        if self.hand:
            self.last = event.pos()
            return
        if self.tracking:
            self.clicked.emit(self.coordinates(event), 2 if event.button() == R else 1)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.hand:
            delta = event.pos() - self.last
            self.last = event.pos()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - delta.x()
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - delta.y()
            )
            return
        uv = self.coordinates(event)
        if self.cal is not None:
            x, y = self.cal.mm(uv)
            self.cursor_mm.emit(f"X  {x:+.2f}   Y  {y:+.2f} mm")
        else:
            self.cursor_mm.emit(f"u  {uv[0]:.1f}   v  {uv[1]:.1f} px")
        if self.tracking:
            self.moved.emit(uv)
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.hand:
            self.hand = False
        elif self.tracking:
            self.released.emit(self.coordinates(event))
        else:
            super().mouseReleaseEvent(event)

    def xy(self, pts):
        return (self.cal.px(pts) if self.cal else np.asarray(pts)) - 0.5

    def label(self, pos, msg, color="#123047", size=12):
        font = QFont("Yu Gothic UI")
        font.setPixelSize(max(12, round(size * self.unit * 1.48)))
        font.setBold(True)
        tmp = self.scene().addSimpleText(msg, font)
        tmp.setBrush(QColor("white"))
        box = tmp.boundingRect()
        start = point(pos) - box.center()
        tmp.setPos(start)
        for n in (0, 1, -1, 2, -2, 3, -3, 4, -4):
            tmp.setPos(start + QPointF(0, n * (box.height() + 7 * self.unit)))
            if not any(
                v.zValue() == 4 for v in self.scene().items(tmp.sceneBoundingRect())
            ):
                break
        bg = self.scene().addRect(
            box.translated(tmp.pos()).adjusted(
                -4 * self.unit, -2 * self.unit, 4 * self.unit, 2 * self.unit
            ),
            QPen(Qt.PenStyle.NoPen),
            QColor(color),
        )
        tmp.setZValue(5)
        bg.setZValue(4)
        self.dynamic.extend([bg, tmp])
        return tmp

    def stroke(self, pts, color, width=1.5, close=False, fill=None, dashed=False):
        style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine
        obj = self.scene().addPath(
            path_of(pts, close),
            pen(color, width * self.unit, style),
            QBrush(QColor(fill)) if fill else QBrush(Qt.BrushStyle.NoBrush),
        )
        self.dynamic.append(obj)
        return obj

    def base(self, image, cal=None, pad=0, reset=False):
        self.scene().clear()
        self.dynamic = []
        self.cal = cal
        if image is None:
            self.setSceneRect(0, 0, 800, 600)
            self.unit = 1
            self.label([400, 300], "写真を開く   /   デモを読み込む", "#15394a", 20)
        else:
            h, w = image.shape[:2]
            self.unit = max(w / 1000, h / 760, 0.8)
            pad *= self.unit
            self.setSceneRect(-pad, -pad, w + 2 * pad, h + 2 * pad)
            self.scene().addPixmap(QPixmap.fromImage(rgb_image(image)))
        if reset or self.fitting:
            self.fit()

    def clear_vectors(self):
        self.dim_labels = []
        for obj in self.dynamic:
            self.scene().removeItem(obj)
        self.dynamic.clear()

    def dimension(self, a, b, axis, offset, dim=None):
        idx = 0 if axis == "X" else 1
        delta = b[idx] - a[idx]
        if abs(delta) < 0.001:
            return
        u, v = np.array(a, float), np.array(b, float)
        u[1 - idx] = v[1 - idx] = offset
        pa, pb, pu, pv = self.xy([a, b, u, v])
        color = "#095094" if idx == 0 else "#006452"
        self.stroke([pa, pu, pv, pb], "#ffffff", 3)
        self.stroke([pa, pu, pv, pb], color, 1.4)
        arrow = min(7 * self.unit, np.linalg.norm(pv - pu) / 3)
        for start, end in [(pu, pv), (pv, pu)]:
            e = (end - start) / np.linalg.norm(end - start)
            side = np.array([-e[1], e[0]]) * 0.45
            self.stroke(
                [start + arrow * (e + side), start, start + arrow * (e - side)], color
            )
        center = (pu + pv) / 2
        pos = center
        if dim and "text" in dim:
            pos = self.xy(dim["text"])
            self.stroke([center, pos], color, 1)
        label = self.label(pos, f"{axis} {delta:+.1f} mm", color, 11)
        if dim:
            self.dim_labels.append((label, dim))

    def grid(self, shape, origin, grid=True):
        h, w = shape[:2]
        corners = self.cal.mm([[0, 0], [w, 0], [0, h], [w, h]]) - origin
        lo, hi = corners.min(axis=0), corners.max(axis=0)
        step = 10 * max(1, math.ceil(max(hi - lo) / 1500))
        for i in (0, 1):
            for val in np.arange(np.ceil(lo[i] / step) * step, hi[i], step):
                ends = np.array([[val, lo[1 - i]], [val, hi[1 - i]]])
                uv = self.xy((ends[:, ::-1] if i else ends) + origin)
                if grid or val == 0:
                    self.stroke(
                        uv, "#88497686" if val else "#1262ad", 0.8 if val else 1.6
                    )
                v = uv[1] - uv[0]
                # Project physical ticks onto the top or left photo border.
                for ax in (1 - i, i):
                    if abs(v[ax]) < 1e-7:
                        continue
                    pt = uv[0] - v * uv[0, ax] / v[ax]
                    if 0 <= pt[1 - ax] <= (w if ax else h):
                        normal = np.eye(2)[ax]
                        self.stroke([pt, pt + normal * 7 * self.unit], "#184c64", 1.5)
                        if abs(val % (5 * step)) < 0.001:
                            self.label(
                                pt + normal * 18 * self.unit,
                                f"{'XY'[i]} {val:g}",
                                size=10,
                            )
                        break

    def plates(
        self,
        plates,
        active=-1,
        origin=None,
        dimensions=(),
        bad=(),
        labels=None,
        auto=False,
    ):
        for j, q in enumerate(plates):
            color = "#ad341b" if j in bad else ("#036e67" if j != active else "#c4640b")
            uv = self.xy(q.outline())
            self.stroke(uv, "#ffffff", 4, True)
            self.stroke(
                uv, color, 2.2, True, "#28ff9900" if j == active else "#240091b0"
            )
            p = self.xy(q.center)
            for e in np.eye(2) * 6 * self.unit:
                self.stroke([p - e, p + e], "#ffffff", 3)
                self.stroke([p - e, p + e], color, 1.4)
            self.label(p + [0, -17 * self.unit], labels[j] if labels else q.name, color)
        if origin is not None:
            self.label(self.xy(origin), "O", "#183748", 11)
            if auto and auto != "all" and active >= 0:
                b = plates[active].center
                offset = 30 * self.unit / self.cal.scale
                self.dimension(origin, b, "X", max(origin[1], b[1]) + offset)
                self.dimension(origin, b, "Y", min(origin[0], b[0]) - offset)
        if auto == "all" and origin is not None:
            outline = np.vstack([q.outline() for q in plates])
            for i, axis in enumerate("XY"):
                groups = {}
                for q in plates:
                    groups.setdefault(round(q.center[i], 5), q.center)
                edge = outline[:, 1 - i].min() if i else outline[:, 1 - i].max()
                for n, key in enumerate(
                    sorted(groups, key=lambda x: abs(x - origin[i]))
                ):
                    off = (
                        edge
                        + (-1 if i else 1) * (n + 1) * 34 * self.unit / self.cal.scale
                    )
                    self.dimension(origin, groups[key], axis, off)
        for dim in dimensions:

            def resolve(k, dim=dim):
                anchor = dim[k]
                if anchor["index"] == -2:
                    return origin
                if anchor["index"] < 0:
                    return anchor["point"]
                q = plates[anchor["index"]]
                return np.asarray(anchor["point"]) @ rotation(q.angle).T + q.center

            self.dimension(resolve("a"), resolve("b"), dim["axis"], dim["offset"], dim)

    def render_report(self, painter, width, height, title, summary):
        painter.fillRect(QRectF(0, 0, width, height), QColor("white"))
        painter.save()
        painter.scale(width / 1600, height / 900)
        painter.fillRect(QRectF(0, 0, 1600, 73), QColor("#123448"))
        painter.setPen(QColor("white"))
        font = QFont("Yu Gothic UI")
        font.setPixelSize(27)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(QRectF(32, 0, 1540, 73), Qt.AlignmentFlag.AlignVCenter, title)
        area = QRectF(24, 90, 1090, 790)
        painter.fillRect(area, QColor("#eff4f6"))
        region = self.scene().itemsBoundingRect().adjusted(-8, -8, 8, 8)
        rotated = QTransform().rotate(self.rotation).mapRect(region)
        ratio = min(area.width() / rotated.width(), area.height() / rotated.height())
        dest = QRectF(0, 0, region.width() * ratio, region.height() * ratio)
        painter.save()
        painter.translate(area.center())
        painter.rotate(self.rotation)
        dest.moveCenter(QPointF(0, 0))
        self.scene().render(painter, dest, region)
        painter.restore()
        for i, line in enumerate(summary):
            font.setPixelSize(19 if i else 22)
            font.setBold(i == 0)
            painter.setFont(font)
            painter.setPen(QColor("#0a6c64" if i == 0 else "#17364a"))
            painter.drawText(
                QRectF(1142, 118 + 39 * i, 445, 38), Qt.AlignmentFlag.AlignVCenter, line
            )
        painter.restore()

    def original_image(self, path, shape):
        h, w = shape[:2]
        device = QImage(w, h, QImage.Format.Format_RGB32)
        painter = QPainter(device)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            rect = QRectF(0, 0, w, h)
            self.scene().render(painter, rect, rect)
        finally:
            painter.end()
        check(device.save(str(path)), "画像を保存できません")

    def report(self, path, title, summary, width=2400):
        height = round(width * 9 / 16)
        ext = Path(path).suffix.lower() if path else ""
        if ext == ".svg":
            device = QSvgGenerator()
            device.setFileName(str(path))
            device.setSize(QSize(width, height))
            device.setViewBox(QRectF(0, 0, width, height))
            device.setResolution(96)
        elif ext == ".pdf":
            device = QPdfWriter(str(path))
            device.setResolution(144)
            device.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
            device.setPageOrientation(QPageLayout.Orientation.Landscape)
            width = device.width()
            height = round(width * 9 / 16)
        else:
            device = QImage(width, height, QImage.Format.Format_RGB32)
        painter = QPainter(device)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.render_report(painter, width, height, title, summary)
        finally:
            painter.end()
        if isinstance(device, QImage):
            if path:
                check(device.save(str(path)), "画像を保存できません")
            return device


def template(path, item, plates, origin, paper="A3", marks=()):
    """Millimetre drawing in printer coordinates. Never auto-scale to fit."""
    from .trial import support

    check(item.cal.method and item.carrier is not None, "校正と載体輪郭が必要です")
    boundary = support(item)
    check(not boundary.is_empty and bool(plates), "輪郭と銅板を確認してください")
    lo = np.min([boundary.bounds[:2], *marks, origin], axis=0)
    hi = np.max([boundary.bounds[2:], *marks, origin], axis=0)
    for q in plates:
        lo = np.minimum(q.outline().min(axis=0), lo)
        hi = np.maximum(q.outline().max(axis=0), hi)
    size = hi - lo
    writer = QPdfWriter(str(path))
    writer.setResolution(600)
    writer.setPageSize(QPageSize(getattr(QPageSize.PageSizeId, paper)))
    if size[0] > size[1]:
        writer.setPageOrientation(QPageLayout.Orientation.Landscape)
    scale = writer.resolution() / 25.4
    available = np.array([writer.width(), writer.height()]) / scale - [26, 36]
    tiles = np.maximum(1, np.ceil((size - 10) / (available - 10))).astype(int)
    check(tiles.prod() <= 100, "寸法または用紙サイズを確認してください")
    painter = QPainter(writer)
    try:
        for row in range(tiles[1]):
            for col in range(tiles[0]):
                if row + col:
                    writer.newPage()
                painter.save()
                painter.scale(scale, scale)
                painter.setPen(pen("#102f42", 0.25))
                font = QFont("Yu Gothic UI")
                font.setPixelSize(4)
                painter.setFont(font)
                painter.drawText(
                    point([4, 6]),
                    f"HTRBench    1:1  /  100%    {paper}    {col + 1},{row + 1}  /  {tiles[0]}×{tiles[1]}    rev.{item.revision}",
                )
                for axis in [0, 1]:
                    a = np.array([6, 16])
                    e = np.eye(2)[axis]
                    painter.drawLine(point(a), point(a + 100 * e))
                    for n in range(0, 101, 10):
                        painter.drawLine(
                            point(a + n * e),
                            point(
                                a
                                + n * e
                                + np.eye(2)[1 - axis] * (-3 if n % 50 == 0 else -1)
                            ),
                        )
                painter.drawText(point([110, 17]), "X / Y   100 mm")
                painter.translate(16, 23)
                painter.setClipRect(QRectF(-3, -3, available[0] + 6, available[1] + 6))
                start = np.array([col, row]) * (available - 10)

                def page(pts, start=start):
                    return (np.asarray(pts) - [lo[0], hi[1]]) * [1, -1] - start

                for poly in getattr(boundary, "geoms", [boundary]):
                    for shape in [poly.exterior, *poly.interiors]:
                        painter.drawPath(path_of(page(shape.coords), True))
                for q in plates:
                    painter.drawPath(path_of(page(q.outline()), True))
                    painter.drawText(point(page(q.center) + [2, -2]), q.name)
                for xy in [origin, *marks, *[q.center for q in plates]]:
                    p = page(xy)
                    for d in np.eye(2) * 2:
                        painter.drawLine(point(p - d), point(p + d))
                painter.drawText(point(page(origin) + [2, 5]), "O")
                painter.setPen(pen("#516e79", 0.14, Qt.PenStyle.DashLine))
                for axis in [0, 1]:
                    for offset in [5, available[axis] - 5]:
                        a = offset * np.eye(2)[axis]
                        painter.drawLine(
                            point(a),
                            point(a + available[1 - axis] * np.eye(2)[1 - axis]),
                        )
                painter.restore()
    finally:
        painter.end()
    return int(tiles.prod())
