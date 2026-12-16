"""Run python -m htrbench for the desktop, or pass --report/--batch."""

import argparse
import json
import sys
from pathlib import Path

from .model import ROI, demo
from .storage import load, save


def main():
    parser = argparse.ArgumentParser(description="HTRBench")
    parser.add_argument("project", nargs="?", type=Path)
    sample = parser.add_mutually_exclusive_group()
    sample.add_argument("--demo", action="store_true")
    sample.add_argument(
        "--tp-demo", action="store_true", help="16 synthetic heating runs"
    )
    parser.add_argument("--tp-report", type=Path)
    parser.add_argument(
        "--logger-dir",
        type=Path,
        help="Check archived runs against original CSVs during TP report export",
    )
    parser.add_argument("--report", type=Path)
    parser.add_argument("--batch", type=Path, help="ROI array (JSON)")
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    if args.logger_dir and not args.tp_report:
        parser.error("--logger-dir requires --tp-report")
    if args.project and (args.demo or args.tp_demo):
        parser.error("supply either a project or a demo")
    if args.tp_demo:
        from .example import training

        project = training()
    else:
        project = (
            load(args.project) if args.project else (demo() if args.demo else None)
        )
    if args.report or args.batch or args.save or args.tp_report:
        if not project:
            parser.error("supply a project or --demo")
        if args.batch and not args.report:
            parser.error("--batch requires --report")
        if args.save:
            save(project, args.save)
        if args.tp_report:
            from .trial import export_trials

            records = [item for item in project.items if item.trials]
            if not records:
                parser.error("no TP records")
            failures = 0
            for j, item in enumerate(records, 1):
                checks = export_trials(
                    item,
                    args.tp_report
                    if len(records) == 1
                    else args.tp_report / f"item_{j:03}",
                    logger_dir=args.logger_dir,
                )
                failures += sum(
                    r["status"] in ("source error", "mismatch") for r in checks
                )
            if args.logger_dir and failures:
                parser.error(f"{failures} verification errors. See verification.csv")
        if args.report:
            from .reports import batch, export

            if args.batch:
                rois = [
                    ROI(**v)
                    for v in json.loads(args.batch.read_text(encoding="utf-8-sig"))
                ]
                batch(project, rois, args.report)
            else:
                export(project, args.report)
        return
    from PySide6.QtWidgets import QApplication

    from .ui import Window

    app = QApplication(sys.argv[:1])
    window = Window(project)
    if args.tp_demo:
        window.tabs.setCurrentIndex(4)
        window.run_select.setCurrentIndex(1)
        window.view_record()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
