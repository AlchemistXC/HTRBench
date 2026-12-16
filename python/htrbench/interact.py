"""Mouse interaction modes for the shared analysis and TP canvas."""

from copy import deepcopy
from dataclasses import replace

import cv2 as cv
import numpy as np

from . import vision
from .geometry import inside
from .model import ROI, check, rotation

TOOLS = {
    "crop": ("部分試料の左上と右下を指定。元画像は保持します", 2),
    "refs": ("基準線 1、2 の始点と終点を順番に指定", 4),
    "corners": ("矩形の左上 → 右上 → 右下 → 左下", 4),
    "carrier": ("載体の外周を指定し、右クリックで確定", 0),
    "polygon": ("測定領域の頂点を指定し、右クリックで確定", 0),
    "forbid": ("除外領域の頂点を指定し、右クリックで確定", 0),
    "datum": ("原点、次に X 軸の正方向を指定", 2),
    "origin": ("寸法の基準点を指定", 1),
    "mark": ("位置合わせ用の目印を指定", 1),
    "axis": ("U1 → U2 → U3 → L1 → L2 → L3 の順に各列の外端、内端を指定", 12),
    "X": ("水平寸法の始点、終点、引出線の位置を指定", 3),
    "Y": ("垂直寸法の始点、終点、引出線の位置を指定", 3),
}


class Interaction:
    def tip(self):
        text, n = TOOLS[self.tool]
        return f"{text}    {len(self.points)} / {n or '…'}    ·    Esc 取消"

    def start(self, tool):
        if self.page == 4:
            self.tp_mode.setCurrentIndex(0)
        check(self.item.raw is not None, "先に写真を読み込んでください")
        if tool in ("refs", "corners", "carrier", "crop"):
            self.cal_view.setCurrentIndex(0)
        else:
            check(self.item.cal.method, "校正が必要です")
            self.cal_view.setCurrentIndex(1)
        self.points = []
        self.tool = tool
        self.refresh()

    def chain_dimensions(self):
        check(self.tp_mode.currentIndex() == 0, "配置画面に切り替えてください")
        self.remember()
        self.plan["chain"] = not self.plan.get("chain", False)
        self.refresh()

    def cancel(self):
        self.tool = ""
        self.points = []
        self.refresh()

    def snapshot(self):
        if self.page == 1:
            return (self.item.wire, self.item.cold)
        if self.page == 2:
            return deepcopy(self.project.roi)
        if self.page == 4:
            return deepcopy(self.item.plans)

    def remember(self):
        self.undo_stack.append((self.page, self.snapshot()))
        self.undo_stack = self.undo_stack[-10:]
        self.redo_stack.clear()

    def restore(self, source, target):
        if not source or source[-1][0] != self.page:
            return
        idx, state = source.pop()
        target.append((idx, self.snapshot()))
        if idx == 1:
            if state[0] is None:
                self.item.wire = self.item.cold = None
                self.item.edges = []
                self.item.dirty = False
                self.item.counts = (0, 0, 0)
            else:
                self.item.edit(*state)
        elif idx == 2:
            self.project.roi = state
        else:
            self.item.plans = state
            self.sync_tp()
        self.refresh()

    def undo(self):
        self.restore(self.undo_stack, self.redo_stack)

    def redo(self):
        self.restore(self.redo_stack, self.undo_stack)

    def anchor(self, xy):
        choices = [(-2, self.plan["origin"], (0, 0))]
        for j, q in enumerate(self.plan["plates"]):
            pts = q.outline()
            for pos in [q.center, *pts, *((pts + np.roll(pts, 1, axis=0)) / 2)]:
                local = np.subtract(pos, q.center) @ rotation(q.angle)
                choices.append((j, pos, local))
        i, pos, local = min(choices, key=lambda v: np.linalg.norm(xy - v[1]))
        if np.linalg.norm(xy - pos) * self.item.cal.scale * self.canvas.zoom() < 14:
            return {"index": i, "point": list(local)}
        return {"index": -1, "point": list(xy)}

    def finish_tool(self):
        it = self.item
        k = self.tool
        pts = np.asarray(self.points)
        self.tool = ""
        self.points = []
        if k == "crop":
            self.project.items.append(vision.crop_item(it, pts))
            self.list_items(len(self.project.items) - 1)
            return
        if k in ("refs", "corners"):
            self.pending[k] = pts
        elif k == "carrier":
            mask = np.zeros(it.raw.shape[:2], "uint8")
            cv.fillPoly(mask, [np.rint(pts - 1).astype("int32")], 1)
            check(mask.any(), "輪郭を再指定してください")
            self.set_carrier(mask > 0)
        elif k == "datum":
            from .projection import move_roi, projector

            old = it.cal
            it.datum(*pts)
            self.project.roi = move_roi(
                self.project.roi, projector(old, it.cal, np.eye(3))
            )
            self.undo_stack.clear()
            self.redo_stack.clear()
            self.sync_tp()
        elif k == "polygon":
            self.remember()
            self.project.roi = ROI.polygon(it.cal.mm(pts))
            self.sync_roi()
        else:
            self.remember()
            xy = it.cal.mm(pts)
            if k == "origin":
                self.plan["origin"] = list(xy[0])
            elif k == "mark":
                self.plan["marks"].append(xy[0].tolist())
            elif k == "forbid":
                ROI.polygon(xy)
                self.plan["checks"]["forbidden"].append(xy.tolist())
                self.boundary = None
            elif k == "axis":
                self.plan["axes"] = xy.reshape(6, 2, 2).tolist()
            else:
                self.plan["dimensions"].append(
                    {
                        "a": self.anchor(xy[0]),
                        "b": self.anchor(xy[1]),
                        "axis": k,
                        "offset": xy[-1, int(k == "X")],
                    }
                )
        self.refresh()

    def press(self, uv, button):
        self.safe(self.do_press, uv, button)

    def do_press(self, uv, button):
        it = self.item
        if self.tool:
            n = TOOLS[self.tool][1]
            if button == 2:
                if n == 0 and len(self.points) >= 3:
                    self.finish_tool()
                else:
                    self.cancel()
                return
            self.points.append(uv)
            self.canvas.label(uv - 0.5, str(len(self.points)), "#b24a15")
            if len(self.points) > 1 and (
                self.tool not in ("axis", "refs") or len(self.points) % 2 == 0
            ):
                self.canvas.stroke(np.array(self.points[-2:]) - 0.5, "#ee8124")
            self.hint.setText(self.tip())
            if len(self.points) == n:
                self.finish_tool()
            return
        if it.image is None:
            return
        if self.page == 1:
            self.remember()
            i = self.brushmode.currentIndex()
            action = (
                ["", "add", "erase", "cold", "warm"][i]
                if button == 1
                else ("warm" if i >= 3 else "erase")
            )
            self.drag = ("stroke", action, [uv])
            return
        xy = it.cal.mm(uv)
        if self.page == 4 and self.enabled("dims"):
            for label, d in self.canvas.dim_labels:
                if label.sceneBoundingRect().contains(*list(uv - 0.5)):
                    self.remember()
                    self.drag = ("text", d)
                    return
            for d in reversed(self.plan["dimensions"]):
                if (
                    abs(d["offset"] - xy[int(d["axis"] == "X")])
                    * it.cal.scale
                    * self.canvas.zoom()
                    < 5
                ):
                    self.remember()
                    self.drag = ("dim", d)
                    return
        if not self.enabled("plates") or self.page not in (2, 4):
            return
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        plates = [self.project.roi] if self.page == 2 else self.plan["plates"]
        for j, q in enumerate(plates):
            if self.page == 2 and q.shape == "poly":
                idx = int(np.argmin(np.linalg.norm(q.outline() - xy, axis=1)))
                if (
                    np.linalg.norm(q.outline()[idx] - xy)
                    * self.item.cal.scale
                    * self.canvas.zoom()
                    < 9
                ):
                    self.remember()
                    self.drag = ("vertex", q, idx)
                    return
            local = (xy - q.center) @ rotation(q.angle)
            handle = np.linalg.norm(local - np.array(q.size) * [0.5, -0.5]) < 3
            if inside(q, xy) or handle:
                if self.page == 4:
                    self.set_active(j)
                    if q.name in self.plan["locked"]:
                        return
                spin = bool(
                    QApplication.keyboardModifiers()
                    & Qt.KeyboardModifier.ControlModifier
                )
                self.remember()
                mode = (
                    "rotate"
                    if spin
                    else ("resize" if self.page == 2 and handle else "move")
                )
                self.drag = (mode, q, xy)
                return

    def move_at(self, uv):
        if self.drag is not None:
            self.safe(self.do_move, uv)

    def do_move(self, uv):
        mode = self.drag[0]
        if mode == "stroke":
            _, action, pts = self.drag
            self.canvas.stroke(
                np.array([pts[-1], uv]) - 0.5,
                "#ca3931" if action == "add" else "#657e8c",
                2 * self.radius.value() / self.canvas.unit,
            )
            pts.append(uv)
            return
        xy = self.item.cal.mm(uv)
        if mode == "text":
            self.drag[1]["text"] = xy.tolist()
        elif mode == "dim":
            d = self.drag[1]
            d["offset"] = float(xy[int(d["axis"] == "X")])
        else:
            _, q, first = self.drag
            if mode == "vertex":
                points = q.outline()
                points[first] = xy
                try:
                    moved = replace(ROI.polygon(points, q.name), rings=q.rings)
                except ValueError:
                    return
            elif mode == "rotate":

                def angle(p):
                    return np.degrees(np.arctan2(*(p - q.center)[::-1]))

                moved = replace(
                    q,
                    angle=float((q.angle + angle(xy) - angle(first) + 180) % 360 - 180),
                )
            elif mode == "resize":
                moved = q.resized(
                    np.maximum(1, 2 * abs((xy - q.center) @ rotation(q.angle)))
                )
            else:
                moved = replace(q, center=tuple(np.array(q.center) + (xy - first)))
            if self.page == 2:
                self.project.roi = moved
                self.sync_roi()
                self.update_analysis(True)
            else:
                self.plan["plates"][self.active] = moved
                self.tp_fields()
        self.vectors()

    def release_at(self, uv):
        if self.drag is not None:
            self.safe(self.finish_drag, uv)

    def finish_drag(self, uv):
        self.do_move(uv)
        drag, self.drag = self.drag, None
        if drag[0] == "stroke":
            it = self.item
            wire = (
                it.wire.copy()
                if it.wire is not None
                else np.zeros(it.image.shape[:2], bool)
            )
            cold = it.cold.copy() if it.cold is not None else np.zeros_like(wire)
            vision.brush(wire, cold, drag[2], int(self.radius.value()), drag[1])
            it.edit(wire, cold)
            self.refresh()
        elif self.page == 2:
            self.update_analysis()
        else:
            self.tp_update()
            self.vectors()
