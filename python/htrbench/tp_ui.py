"""Placement, report preparation, data acquisition and paired comparisons."""

from copy import deepcopy
from dataclasses import replace

import numpy as np
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QLineEdit

from . import audit, logger, reports, study, trial
from .canvas import template
from .model import SLOTS, check
from .widgets import Mapping, checked, combo, label, number, put, row


class TrialUI:
    def display_item(self):
        if self.page == 4 and self.tp_mode.currentIndex() == 1:
            return self.item.frame(self.item.trials.get(self.run["run_id"]))
        return self.item

    def tp_ui(self, l):
        self.schedule = trial.schedule()
        self.active = 0
        self.boundary = None
        self.tp_rows = []
        self.run_select = combo(
            [r["run_id"] + "  /  " + r["layout"] for r in self.schedule]
        )
        self.run_select.activated.connect(lambda: self.safe(self.tp_select))
        self.tp_mode = combo(
            [
                "配置  /  検査",
                "計測  /  温度",
                "評価  /  ペア差",
                "再現性",
                "探索的な関連",
                "グリッド試験",
                "通電一覧",
            ]
        )
        self.tp_mode.activated.connect(lambda: self.safe(self.refresh))
        row(l, self.tp_mode, self.run_select)
        self.info_tp = label("", "result")
        l.addWidget(self.info_tp)
        l.addWidget(label("銅板配置   /   mm", "section"))
        self.which = combo(SLOTS)
        self.which.activated.connect(lambda j: self.safe(self.set_active, j))
        self.count = number(6, 1, 6, 0)
        self.locked = checked("固定", False)
        self.locked.clicked.connect(lambda: self.safe(self.lock))
        row(
            l,
            "枚数",
            self.count,
            self.button("変更", self.resize_plan),
            self.which,
            self.locked,
        )
        self.coords = [number() for _ in range(3)]
        row(l, "X", self.coords[0], "Y", self.coords[1], "°", self.coords[2])
        self.edit_controls = [
            self.button("座標を適用", self.change_plate, True),
            self.button("一括移動", self.offset_group),
            self.button("戻す", self.undo),
        ]
        row(l, *self.edit_controls)
        self.tag = combo(["位置 ID", "板番号・条件", "線長 mm"])
        self.tag.activated.connect(lambda: self.safe(self.refresh))
        self.auto_dim = checked("原点から寸法", True)
        self.auto_dim.clicked.connect(lambda: self.safe(self.refresh))
        row(l, self.tag, self.auto_dim)
        row(
            l,
            self.button("原点", lambda: self.start("origin")),
            self.button("水平寸法", lambda: self.start("X")),
            self.button("垂直寸法", lambda: self.start("Y")),
            self.button("消去", self.pop_dim),
        )
        row(
            l,
            self.button("目印を追加", lambda: self.start("mark")),
            self.button("除外領域", lambda: self.start("forbid")),
        )
        row(
            l,
            self.button("連続寸法 切替", self.chain_dimensions),
            self.button("X 軸を水平", lambda: self.canvas.orient(self.item.cal.angle)),
            self.button("回転解除", lambda: self.canvas.orient(0)),
        )
        row(
            l,
            self.button("配置を登録", self.keep_layout),
            self.button("呼び出し", self.restore_layout),
        )
        l.addWidget(label("図面・レポート", "section"))
        self.language = combo(["日本語", "中文"])
        self.paper = combo(["A3", "A4"])
        row(
            l,
            self.language,
            self.button("画像 / SVG / PDF", self.save_layout),
            self.button("コピー", lambda: self.render_tp(None)),
        )
        l.addWidget(self.button("原画像の解像度で PNG を保存", self.full_image))
        row(l, self.paper, self.button("原寸 1:1 型紙 PDF", self.print_template))
        l.addWidget(label("測点の生成と位置誤差", "section"))
        self.pitch = number(0, 0)
        self.inset = [number(23, 0), number(23, 0)]
        row(l, "ピッチ", self.pitch, "外", self.inset[0], "内", self.inset[1])
        self.alt = checked("X を G−2 に置換", False)
        l.addWidget(self.alt)
        row(
            l,
            self.button("6 列の両端を指定", lambda: self.start("axis")),
            self.button("通電表を適用", self.apply_layout, True),
        )
        self.errors = [number(2, 0), number(0, 0, 180), number(15, 0.01)]
        row(l, "±mm", self.errors[0], "±°", self.errors[1], "周辺", self.errors[2])
        row(
            l,
            self.button("配置を検査", self.recheck),
            self.button("等長候補を探索", self.suggest),
        )
        row(
            l,
            self.button("列別の内移量を設定", self.individual_offsets),
            self.button("共通値に戻す", self.reset_offsets),
        )
        row(
            l,
            self.button("全通電を検査", self.preflight),
            self.button("手動配置を割当", self.assign_manual),
        )
        l.addWidget(self.button("別の通電表を読み込む (CSV)", self.import_schedule))
        l.addWidget(label("通電ごとの記録    /    s", "section"))
        self.assembly = QLineEdit("A01")
        self.notes = QLineEdit()
        row(l, "組付 ID", self.assembly, "備考", self.notes)
        self.control = QLineEdit()
        self.mount = QLineEdit()
        self.stop_reason = QLineEdit()
        row(l, "線温の測点", self.control, "停止理由", self.stop_reason)
        row(l, "Trim・接触条件", self.mount)
        self.sync_source = combo(["単一ロガー", "同期確認済み", "同期未確認"])
        self.sync_event = QLineEdit()
        self.sync_offset = number(0, prec=4)
        row(l, self.sync_source, "補正済 Δt (s)", self.sync_offset)
        row(l, "同期イベント", self.sync_event)
        row(l, self.button("銅板・センサー台帳", self.plate_setup))
        self.times = [number(v, prec=3) for v in (0, 0, 0, 5, 0)]
        row(l, "開始", self.times[0], "遮断", self.times[1])
        row(l, "評価", self.times[2], "基線", self.times[3], "追跡", self.times[4])
        self.drive = combo(["unknown", "DC", "PWM", "synchronous VI"])
        self.meter = QLineEdit()
        self.meter.setPlaceholderText("開始, 遮断  (任意)")
        row(l, "積算 Wh", self.meter)
        self.rt_est = checked("検証済み全体 R(T) 表で直流電力量を推定", False)
        l.addWidget(self.rt_est)
        row(l, "電源", self.drive, self.button("6 ch CSV を登録", self.register, True))
        row(
            l,
            self.button("記録を確認", self.view_record),
            self.button("集計から除外 / 復帰", self.exclude),
        )
        row(
            l,
            self.button("原本 CSV と照合", self.verify_sources),
            self.button("別試料に再評価", self.recalculate),
        )
        l.addWidget(
            label(
                "初回 M0 は評価対象外です。開始前の温度記録を含めてください。遮断と評価時刻は実測条件で設定します。",
                "hint",
            )
        )

    def plate_setup(self):
        from PySide6.QtWidgets import (
            QDialog,
            QDialogButtonBox,
            QTableWidget,
            QTableWidgetItem,
            QVBoxLayout,
        )

        dlg = QDialog(self)
        dlg.setWindowTitle("銅板・センサー台帳  /  既存の記録には反映しません")
        layout = QVBoxLayout(dlg)
        fields = {
            "mass_g": "質量 g",
            "thickness_mm": "厚さ mm",
            "probe_id": "温度計 ID",
            "flux_id": "熱流計 ID",
            "flux_direction": "熱流の正方向",
            "fixture": "保持条件",
        }
        table = QTableWidget(6, len(fields))
        table.setHorizontalHeaderLabels(list(fields.values()))
        table.setVerticalHeaderLabels(logger.SENSORS)
        for j, key in enumerate(logger.SENSORS):
            for col, field in enumerate(fields):
                current = self.item.instruments.get(key, {}).get(field, "")
                table.setItem(j, col, QTableWidgetItem(str(current)))
        layout.addWidget(table)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        dlg.resize(820, 350)
        if dlg.exec():
            entries = {
                key: {
                    field: table.item(j, col).text().strip()
                    for col, field in enumerate(fields)
                }
                for j, key in enumerate(logger.SENSORS)
            }
            self.item.instruments = trial.instruments(entries)

    def verify_sources(self):
        check(self.item.trials, "測定記録がありません")
        folder = QFileDialog.getExistingDirectory(self, "原本 CSV フォルダー")
        if folder:
            results = audit.verify(self.item, folder)
            self.show_records(results)
            self.info_tp.setText(
                f"原本照合   /   一致 {sum(r['status'] == 'consistent' for r in results)} 件   /   {len(results)} 件"
            )
            self.hint.setText(
                "source error は原本不一致・未取得、incomplete は欠測、mismatch は再計算値の不一致。"
            )

    def recalculate(self):
        other = audit.recalculate(self.item, *[v.value() for v in self.times[2:]])
        other.selected = False
        self.project.items.append(other)
        self.list_items(len(self.project.items) - 1)
        self.tp_mode.setCurrentIndex(2)
        self.refresh()

    @property
    def plan(self):
        check(self.item.image is not None, "先に校正してください")
        return self.item.plans

    @property
    def run(self):
        return self.schedule[self.run_select.currentIndex()]

    def tp_empty(self):
        self.info_tp.setText("写真を校正してから配置してください")

    def sync_tp(self):
        self.boundary = None
        self.tp_rows = []
        schedule = self.project.study.get("schedule") or trial.schedule()
        if self.schedule != schedule:
            self.schedule = schedule
            self.run_select.clear()
            self.run_select.addItems(
                [r["run_id"] + "  /  " + r["layout"] for r in self.schedule]
            )
        if self.item.image is None:
            return
        if not self.plan:
            self.plan.update(
                plates=trial.plates_default(self.item),
                origin=[0.0, 0.0],
                dimensions=[],
                marks=[],
                locked=[],
                checks={
                    "margin": 2.0,
                    "angle_error": 0.0,
                    "halo": 15.0,
                    "forbidden": [],
                },
                templates={},
            )
        self.active = 0
        self.count.setValue(len(self.plan["plates"]))
        self.pitch.setValue(self.plan.get("pitch", 0))
        self.alt.setChecked(self.plan.get("alternative", False))
        for control, value in zip(self.inset, self.plan.get("insets", [23, 23])):
            control.setValue(value)
            control.setEnabled("local_offsets" not in self.plan)
        for k, v in zip(["margin", "angle_error", "halo"], self.errors):
            v.setValue(self.plan["checks"][k])
        self.tp_fields()

    def tp_fields(self):
        rec = (
            self.item.trials.get(self.run["run_id"])
            if self.tp_mode.currentIndex() == 1
            else None
        )
        plates = rec["plates"] if rec else self.plan["plates"]
        for w in [*self.coords, *self.edit_controls, self.locked, self.count]:
            w.setEnabled(rec is None)
        self.active = min(self.active, len(plates) - 1)
        q = plates[self.active]
        self.count.setValue(len(plates))
        self.which.setCurrentIndex(self.active)
        self.locked.setChecked(bool(rec) or q.name in self.plan["locked"])
        for control, v in zip(self.coords, (*q.center, q.angle)):
            control.setValue(v)

    def set_active(self, j):
        self.active = j
        self.tp_fields()
        self.vectors()

    def lock(self):
        names = self.plan["locked"]
        name = self.plan["plates"][self.active].name
        if name in names:
            names.remove(name)
        else:
            names.append(name)
        self.tp_fields()

    def change_plate(self):
        self.remember()
        q = self.plan["plates"][self.active]
        check(q.name not in self.plan["locked"], "固定を解除してください")
        x, y, a = [v.value() for v in self.coords]
        self.plan["plates"][self.active] = replace(q, center=(x, y), angle=a)
        self.refresh()

    def offset_group(self):
        group, ok = QInputDialog.getItem(
            self,
            "移動",
            "対象",
            ["全体", "上段", "下段", "左列", "中央列", "右列"],
            0,
            False,
        )
        if not ok:
            return
        msg, ok = QInputDialog.getText(self, "一括移動", "ΔX, ΔY (mm)", text="0, 0")
        if ok:
            dx, dy = map(float, msg.split(","))
            self.remember()
            targets = {
                "全体": range(6),
                "上段": range(3),
                "下段": range(3, 6),
                "左列": [0, 3],
                "中央列": [1, 4],
                "右列": [2, 5],
            }
            for j, q in enumerate(self.plan["plates"]):
                if j in targets[group] and q.name not in self.plan["locked"]:
                    self.plan["plates"][j] = replace(
                        q, center=tuple(np.add(q.center, [dx, dy]))
                    )
            self.tp_fields()
            self.refresh()

    def resize_plan(self):
        check(self.tp_mode.currentIndex() == 0, "配置画面に切り替えてください")
        self.remember()
        self.plan["plates"] = (
            self.plan["plates"]
            + trial.plates_default(self.item)[len(self.plan["plates"]) :]
        )[: int(self.count.value())]
        self.plan["dimensions"] = []
        self.plan.pop("assigned", None)
        self.plan.pop("targets", None)
        self.tp_fields()
        self.refresh()

    def pop_dim(self):
        if self.plan["dimensions"]:
            self.remember()
            self.plan["dimensions"].pop()
            self.refresh()

    def keep_layout(self):
        name, ok = QInputDialog.getText(
            self, "配置を登録", "名前", text=self.run["run_id"]
        )
        if ok and name:
            self.plan["templates"][name] = deepcopy(
                {k: v for k, v in self.plan.items() if k != "templates"}
            )

    def restore_layout(self):
        check(self.plan["templates"], "登録済みの配置がありません")
        key, ok = QInputDialog.getItem(
            self, "配置", "名前", list(self.plan["templates"]), 0, False
        )
        if ok:
            self.remember()
            self.item.plans = deepcopy(self.plan["templates"][key]) | {
                "templates": self.plan["templates"]
            }
            self.sync_tp()
            self.refresh()

    def axes(self):
        check("axes" in self.plan, "各列で外端、内端を指定してください")
        return self.plan["axes"]

    def import_schedule(self):
        check(
            not any(i.trials for i in self.project.items),
            "計測を登録する前に通電表を設定してください",
        )
        path = QFileDialog.getOpenFileName(self, "通電表", "", "CSV (*.csv)")[0]
        if path:
            self.project.study["schedule"] = trial.schedule(path)
            for i in self.project.items:
                i.plans.pop("assigned", None)
                for p in i.plans.get("templates", {}).values():
                    p.pop("assigned", None)
            self.sync_tp()
            self.recheck()

    def assign_manual(self):
        check(len(self.plan["plates"]) == 6, "6 枚を指定してください")
        self.plan.update(
            assigned=self.run["run_id"],
            targets=deepcopy(self.plan["plates"]),
            alternative=self.alt.isChecked(),
        )
        self.tag.setCurrentIndex(1)
        self.recheck()

    def individual_offsets(self):
        offsets = self.plan.get("local_offsets", [[v.value()] * 6 for v in self.inset])
        values = []
        for name, initial in zip(("外端 O", "内端 I"), offsets):
            s, ok = QInputDialog.getText(
                self,
                name,
                "U1, U2, U3, L1, L2, L3  (mm)",
                text=", ".join(map(str, initial)),
            )
            if not ok:
                return
            x = list(map(float, s.replace("，", ",").split(",")))
            check(
                len(x) == 6 and np.isfinite(x).all() and min(x) >= 0,
                "各列の内移量を入力してください",
            )
            values.append(x)
        self.plan["local_offsets"] = values
        self.sync_tp()

    def reset_offsets(self):
        self.plan.pop("local_offsets", None)
        self.sync_tp()

    def preflight(self):
        self.recheck()
        rows = []
        for run in self.schedule:
            offsets = self.plan.get("local_offsets", [x.value() for x in self.inset])
            plates = trial.planned(
                run, self.axes(), self.pitch.value(), *offsets, self.alt.isChecked()
            )
            tests = trial.placement(
                self.item, plates, boundary=self.boundary, **self.plan["checks"]
            )
            rows.extend(
                dict(
                    run_id=run["run_id"],
                    condition=run[r["slot"]].replace("_X", "_G-2")
                    if self.alt.isChecked()
                    else run[r["slot"]],
                    **r,
                )
                for r in tests
            )
        self.show_records(rows)
        self.hint.setText(
            f"全候補 {len(rows)} 件  /  要確認 {sum(bool(r['risk']) for r in rows)} 件。実際の位置を照合してください。"
        )
        return rows

    def apply_layout(self):
        axes = self.axes()
        check(not self.plan["locked"], "固定を解除してください")
        pitch = self.pitch.value()
        insets = [x.value() for x in self.inset]
        p = trial.planned(
            self.run,
            axes,
            pitch,
            *self.plan.get("local_offsets", insets),
            self.alt.isChecked(),
        )
        self.remember()
        self.plan.update(
            plates=p,
            targets=deepcopy(p),
            pitch=pitch,
            insets=insets,
            alternative=self.alt.isChecked(),
            assigned=self.run["run_id"],
        )
        self.tp_mode.setCurrentIndex(0)
        self.count.setValue(6)
        self.tp_fields()
        self.recheck()

    def recheck(self):
        for k, v in zip(["margin", "angle_error", "halo"], self.errors):
            self.plan["checks"][k] = v.value()
        self.tp_mode.setCurrentIndex(0)
        self.refresh()

    def suggest(self):
        results = trial.recommend(self.item, self.axes(), self.errors[0].value())
        self.show_records(results)
        self.hint.setText(
            "O / I  内移量の候補 mm   ・   max_error は中心線長との差の最大値 mm"
        )

    def tp_select(self):
        if self.run["run_id"] in self.item.trials:
            self.view_record()
        else:
            self.tp_mode.setCurrentIndex(0)
            self.refresh()

    def view_record(self):
        check(self.run["run_id"] in self.item.trials, "記録がありません")
        cfg = self.item.trials[self.run["run_id"]]["settings"]
        for control, field in zip(
            self.times, ("start", "off", "common", "baseline", "post")
        ):
            control.setValue(cfg.get(field, 5 if field == "baseline" else 0))
        self.tp_mode.setCurrentIndex(1)
        self.refresh()

    def exclude(self):
        rec = self.item.trials.get(self.run["run_id"])
        check(rec and rec["schedule"]["layout"] != "M0", "M0 または記録なし")
        reason, ok = QInputDialog.getText(self, "除外または復帰", "理由（必須）")
        if ok and reason.strip():
            r = rec["schedule"]
            r["analysis_status"] = (
                "exclude" if r["analysis_status"] != "exclude" else "candidate"
            )
            rec["meta"]["review_reason"] = reason
            rec.setdefault("reviews", []).append(
                {"status": r["analysis_status"], "reason": reason}
            )
            self.view_record()

    def register(self):
        self.recheck()
        sync = ("single", "verified", "unconfirmed")[self.sync_source.currentIndex()]
        check(
            sync == "single" or (sync == "verified" and self.sync_event.text().strip()),
            "複数のロガーは時刻合わせ後に同期イベントを記録してください",
        )
        check(self.run["run_id"] not in self.item.trials, "登録済みの通電です")
        check(self.assembly.text().strip(), "組付 ID が必要です")
        check(
            self.plan.get("assigned") == self.run["run_id"],
            "通電表を適用して実際の座標を確認してください",
        )
        path = QFileDialog.getOpenFileName(self, "6 ch CSV", "", "CSV (*.csv)")[0]
        if not path:
            return
        d = Mapping(path, True, self)
        if d.exec():
            settings = {
                k: v.value()
                for k, v in zip(
                    ("start", "off", "common", "baseline", "post"), self.times
                )
            }
            settings["drive"] = self.drive.currentText()
            if self.meter.text().strip():
                settings["meter_wh"] = tuple(
                    map(float, self.meter.text().replace("，", ",").split(","))
                )
            if self.rt_est.isChecked():
                settings["verified_rt"] = self.item.circuit
            trial.freeze(
                self.item,
                self.run,
                self.plan["plates"],
                d.log,
                path,
                d.mapping,
                settings,
                {
                    "assembly": self.assembly.text().strip(),
                    "comment": self.notes.text(),
                    "control": self.control.text(),
                    "mounting": self.mount.text(),
                    "stop_reason": self.stop_reason.text(),
                    "sync": sync,
                    "sync_event": self.sync_event.text().strip()
                    if sync == "verified"
                    else "",
                    "applied_offset_s": self.sync_offset.value()
                    if sync == "verified"
                    else 0,
                },
            )
            self.meter.clear()
            self.notes.clear()
            self.view_record()

    def show_records(self, rows):
        keys = list(dict.fromkeys(k for r in rows for k in r))
        priority = [
            "run_id",
            "slot",
            "plate",
            "condition",
            "dT_common_C",
            "dT_100_C",
            "status",
            "L_in_mm",
            "risk",
            "X_mm",
            "Y_mm",
            "angle_deg",
            "L_min_mm",
            "L_max_mm",
            "L_halo_mm",
            "gap_mm",
            "edge_mm",
        ]
        keys = [k for k in priority if k in keys] + [
            k for k in keys if k not in priority
        ]
        put(self.results, keys, [[r.get(k) for k in keys] for r in rows])

    def tp_update(self):
        self.tp_fields()
        if self.boundary is None:
            self.boundary = trial.support(self.item)
        self.tp_rows = trial.placement(
            self.item,
            self.plan["plates"],
            boundary=self.boundary,
            **self.plan["checks"],
        )
        self.vectors()
        rec = self.item.trials.get(self.run["run_id"])
        mode = self.tp_mode.currentIndex()
        if mode == 6:
            self.show_records(
                [
                    dict(
                        run_id=k,
                        status=r["schedule"]["analysis_status"],
                        **r["meta"],
                        **r["summary"],
                    )
                    for k, r in self.item.trials.items()
                ]
            )
            self.info_tp.setText("通電記録   /   " + str(len(self.item.trials)))
            return
        if mode == 5:
            rows = study.grid_rows(self.item.trials)
            self.show_records(rows)
            self.show_plot(study.grid_plot(rows))
            self.info_tp.setText(f"グリッド試験   /   {len(rows)} 点")
            return
        if mode >= 2:
            rows = trial.paired(self.item.trials) + trial.paired(
                self.item.trials, "dT_100_C"
            )
            self.show_records(
                rows
                if mode == 2
                else study.contrast_summary(rows)
                if mode == 3
                else study.associations(self.item.trials)
            )
            group = {
                (p["assembly"], p["revision"], p["common_s"], p["baseline"])
                for p in rows
            }
            if len(group) == 1 and mode != 4:
                self.show_plot(study.effects_plot(rows))
            if mode == 4:
                self.hint.setText(
                    "通電・位置・板番号を調整した探索的関連です。因果効果や寄与率は示しません。"
                )
            self.info_tp.setText(
                f"記録 {len(self.item.trials)} 件   /   対応差 {len(rows)} 組"
            )
            return
        if mode == 1 and rec:
            self.show_records(rec["rows"])
            event = rec["summary"]["t100_s"]
            info = rec["summary"]
            msg = f"{event:.2f} s" if event is not None else "未到達"
            status = (
                "除外"
                if rec["schedule"]["analysis_status"] == "exclude"
                else "集計対象"
            )
            source = (
                "未測定" if info["power_source"] == "missing" else info["power_source"]
            )
            self.info_tp.setText(
                f"{self.run['run_id']}   {status}   /   100°C  {msg}\n"
                f"評価 {info['common_s']:g} s    遮断 {info['off_s']:g} s    電力 {source}"
            )
            log = rec["log"]
            colors = ["#1673a5", "#d45e2b", "#217952", "#6834bc", "#a43a76", "#5a6e7b"]
            times = log["t"] - rec["settings"]["start"]
            baseline = (times < 0) & (times >= -rec["settings"]["baseline"])
            s = [
                (k, col, np.c_[times, log[k] - log[k][baseline].mean()])
                for k, col in zip(logger.SENSORS, colors)
                if k in log and np.isfinite(log[k]).all()
            ]
            s.append(
                ("HTR", "#333333", np.c_[times, log["Tw"] - log["Tw"][baseline].mean()])
            )
            ymax = max(xy[:, 1].max() for _, _, xy in s)
            for text, x, color in [
                ("t*=", rec["settings"]["common"], "#357588"),
                ("100°C=", event, "#bf512a"),
                ("OFF=", rec["summary"]["off_s"], "#69768a"),
            ]:
                if x is not None and x <= times[-1]:
                    s.append(("", color, np.array([[x, 0], [x, ymax]])))
            self.show_plot(reports.chart(s, "t (s)", "ΔT (°C)", 960, 360))
            self.hint.setText(
                (
                    "保存済みの測定位置"
                    if rec["revision"] == self.display_item().revision
                    else "試料が変更されたため測定位置は非表示"
                )
                + "   /   "
                + rec["source"]
            )
            return
        if mode == 1:
            self.info_tp.setText("この通電の記録はありません")
            return
        self.show_records(self.tp_rows)
        risk = sum(bool(r.get("risk")) for r in self.tp_rows)
        msg = f"{len(self.tp_rows)} 枚   /   要確認 {risk}   /   記録 {len(self.item.trials)} 件"
        if self.item.carrier is None:
            msg += "\n載体不明 ・ 画像範囲のみ"
        if self.plan.get("assigned") != self.run["run_id"]:
            msg += "\n候補未適用 ・ 位置を確認"
        else:
            msg += "\n" + "   ".join(
                self.run[s].replace("_X", "_G-2")
                if self.plan.get("alternative")
                else self.run[s]
                for s in SLOTS
            )
        self.info_tp.setText(msg)

    def tp_vectors(self):
        c = self.canvas
        rec = (
            self.item.trials.get(self.run["run_id"])
            if self.tp_mode.currentIndex() == 1
            else None
        )
        c.tracking = not rec or bool(self.tool)
        if rec and rec["revision"] != self.display_item().revision:
            return
        p = rec or self.plan
        if self.enabled("grid"):
            c.grid(self.display_item().image.shape, p["origin"])
        for pts in p["checks"].get("forbidden", []):
            c.stroke(c.xy(pts), "#a13c1b", 2, True, "#42ed6337")
        for j, xy in enumerate(p["marks"]):
            c.label(c.xy(xy), "+" + str(j + 1))
        if not self.enabled("plates"):
            return
        labels = []
        plates = rec["plates"] if rec else p["plates"]
        rows = rec["rows"] if rec else self.tp_rows
        for j, q in enumerate(plates):
            if self.tag.currentIndex() == 1:
                tag = (
                    (rec["schedule"] if rec else self.run)[q.name]
                    if rec or self.run["run_id"] == p.get("assigned")
                    else q.name + " ?"
                )
                if p.get("alternative"):
                    tag = tag.replace("_X", "_G-2")
            elif (
                self.tag.currentIndex() == 2 and j < len(rows) and "L_in_mm" in rows[j]
            ):
                tag = f"{rows[j]['L_in_mm']:.1f} mm"
            else:
                tag = q.name
            labels.append(tag)
        dims = self.enabled("dims")
        bad = [j for j, r in enumerate(rows) if r.get("risk")]
        auto = "all" if p.get("chain") else self.auto_dim.isChecked()
        c.plates(
            plates,
            min(self.active, len(plates) - 1),
            p["origin"] if dims else None,
            p.get("dimensions", []) if dims else (),
            bad,
            labels,
            dims and auto,
        )

    def full_image(self):
        check(
            self.item.image is not None and self.tp_mode.currentIndex() in (0, 1),
            "配置または測定記録を選択してください",
        )
        if self.tp_mode.currentIndex() == 1:
            rec = self.item.trials.get(self.run["run_id"])
            check(
                rec and rec["revision"] == self.display_item().revision,
                "記録と現在の試料を確認してください",
            )
        path = QFileDialog.getSaveFileName(
            self, "原画像の解像度", "annotated.png", "PNG (*.png)"
        )[0]
        if path:
            self.canvas.original_image(path, self.display_item().image.shape)

    def render_tp(self, path):
        check(self.enabled("plates"), "銅板を表示してください")
        frame = self.display_item()
        rec = (
            self.item.trials.get(self.run["run_id"])
            if self.tp_mode.currentIndex() == 1
            else None
        )
        if rec:
            check(
                rec["revision"] == frame.revision,
                "測定後に試料が更新されました。測定時の工程で出力してください",
            )
        else:
            check(self.tp_mode.currentIndex() == 0, "配置または計測を選択してください")
            self.recheck()
        jp = self.language.currentIndex() == 0
        title = "銅板中心座標" if jp else "铜板中心坐标"
        desc = [
            title + "   /   mm",
            f"HTR    {frame.name[:20]}   rev.{frame.revision}",
            f"{frame.cal.method}   {frame.cal.scale:g} px/mm",
            "ID      Plate       X          Y          L_in",
        ]
        for r in rec["rows"] if rec else self.tp_rows:
            x, y = np.subtract(
                [r["X_mm"], r["Y_mm"]], rec["origin"] if rec else self.plan["origin"]
            )
            length = "—" if "L_in_mm" not in r else f"{r['L_in_mm']:.1f}"
            plate = r.get("plate", "—")
            if not rec and self.plan.get("assigned") == self.run["run_id"]:
                plate = self.run[r["slot"]].split("_")[0]
            desc.append(
                f"{r['slot']}     {plate}      {x:+.1f}     {y:+.1f}     {length}"
            )
        desc.extend(
            [
                "",
                "40 × 40 mm",
                "ヒーター線長 L_in" if jp else "发热线长 L_in",
                "配置候補    /    NOT 1:1" if jp else "候选位置    /    非实寸",
            ]
        )
        name = self.plan.get("assigned", "未確定")
        if rec:
            name = self.run["run_id"]
            desc[-1] = "測定記録    /    NOT 1:1" if jp else "实测记录    /    非实寸"
            desc.append(rec["meta"].get("assembly", "")[:25])
        if frame.cal.method == "synthetic":
            desc.append("合成データ" if jp else "合成数据")
        image = self.canvas.report(path, "HTRBench     /     TP    " + name, desc)
        if path is None:
            QApplication.clipboard().setImage(image)

    def save_layout(self):
        path = QFileDialog.getSaveFileName(
            self, "図面", "layout.png", "PNG (*.png);;SVG (*.svg);;PDF (*.pdf)"
        )[0]
        if path:
            self.render_tp(path)

    def print_template(self):
        self.recheck()
        check(
            all(
                r["outside_mm2"] < 1e-8 and r["overlap_mm2"] < 1e-8
                for r in self.tp_rows
            ),
            "重複と載体の範囲を確認してください",
        )
        path = QFileDialog.getSaveFileName(
            self, "原寸 100% で印刷", "template.pdf", "PDF (*.pdf)"
        )[0]
        if path:
            n = template(
                path,
                self.item,
                self.plan["plates"],
                self.plan["origin"],
                self.paper.currentText(),
                self.plan["marks"],
            )
            self.info_tp.setText(
                f"{n} ページ  /  印刷後に X・Y 各 100 mm を確認してください"
            )
