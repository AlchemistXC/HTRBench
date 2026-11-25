# Goal Mode Prompt for Codex: Build HTRBench (MATLAB)

## Final Goal
Autonomously design, implement, and verify the complete **HTRBench** desktop engineering application in pure MATLAB according to `DESIGN_SPEC.md` and `AGENTS.md` in this repository.

When finished, running `main_HTRBench` in MATLAB R2026a must launch a polished, responsive, crash-safe 4-tab GUI application that includes a built-in **"Load Demo Project"** button so the user can immediately test the entire workflow (calibration, wire extraction & brush editing, ROI analysis with $R(T)$ / $P(t)$ curves and 2D Gaussian heat map, and multi-HTR datum-aligned comparison with CSV/PNG export) without needing external photos first.

## Autonomous Execution Milestones
Execute the following milestones sequentially. After each milestone, update `PROGRESS.md` and verify before proceeding to the next:

### Milestone 1: Project Skeleton, Data Models & I/O
- Create the full package structure (`+model`, `+vision`, `+physics`, `+io`, `+ui`, `tests`, `main_HTRBench.m`).
- Implement all classes in `+model/`: `HTRProject`, `HTRItem`, `CalibrationSpec`, `WireGraph`, `CircuitSpec`, `ROISpec`, `ThermalData`.
- Implement `+io/saveProject.m`, `+io/loadProject.m`, `+io/importLoggerCSV.m`, and `+io/createDemoProject.m`.
- Implement and verify `tests/test_models_and_io.m`.

### Milestone 2: Vision Rectification, Wire Extraction & Unbiased Arc Length
- Implement `+vision/rectifyHTRImage.m` (projective warp to fixed `pxPerMm`, plus bidirectional `pxToPhysicalMM` and `physicalMMToPx` transforms with datum origin and X-axis rotation).
- Implement `+vision/extractWireClassical.m` (channel selection including RGB/Lab, optional illumination flattening, `fibermetric` Frangi enhancement, adaptive thresholding, morphological cleanup).
- Implement `+vision/extractWireONNX.m` (`512x512` overlapping tile inference with graceful fallback if Deep Learning Toolbox is missing).
- Implement `+vision/editMaskBrush.m` (pure mask editing helpers for add/erase wire and non-heating lead masking).
- Implement `+vision/skeletonToWireGraph.m` (`bwskel`, branch/endpoint decomposition, closed-loop handling, `reducepoly` + pure-MATLAB Ramer-Douglas-Peucker fallback, non-heating tagging).
- Implement `+vision/computeLineDensityGrid.m`.
- Implement and verify `tests/test_vision_length.m` asserting `< 2%` length error on synthetic straight, 45-degree diagonal, sinusoidal, and circular wires.

### Milestone 3: Electro-Thermal Physics, ROI Metrics & Multi-HTR Comparison
- Implement `+physics/evalResistance.m` (`linear`, `poly`, `table` with `pchip`).
- Implement `+physics/computePowerVsTemp.m` (series & parallel topologies, multi-voltage, PWM duty cycle).
- Implement `+physics/computePowerVsTime.m` (CSV logger driven preferring $V \cdot I$, cumulative energy via `cumtrapz`, plus optional 1-node `ode45` thermal preview) and `+physics/estimateCopperHeatFlow.m` (Savitzky-Golay / polynomial fallback + cooling loss term).
- Implement `+physics/computeGaussianHeatMap.m` (`imgaussfilt` lateral diffusion with physical `sigma_mm` and `eta`).
- Implement `+physics/evaluateROIMetrics.m` (sub-segment $\le 0.25\text{ mm}$ clipping, wire entry count, resistance-ratio $P_{\mathrm{ROI}}$, power density, concentric rings 50/60/80 mm, $d_{\min}$, rotated 4-quadrant powers + LR/TB imbalance %, internal CV, diffused power).
- Implement `+physics/compareHTRs.m` (datum-aligned multi-HTR comparison with all 3 normalization modes: `rated_20C`, `matched_instant_power`, `matched_total_energy`).
- Implement `+io/exportTrainingPatch.m` and `+io/exportComparisonReport.m`.
- Implement and verify `tests/test_physics_rt.m` and `tests/test_roi_and_compare.m`.

### Milestone 4: Programmatic Pure-`.m` GUI & Full Integration
- Implement `+ui/HTRMainApp.m`, `+ui/TabCalibration.m`, `+ui/TabExtraction.m`, `+ui/TabAnalysis.m`, `+ui/TabCompare.m`, and `main_HTRBench.m` strictly using `uifigure` + `uigridlayout` (NO `.mlapp`, NO absolute pixel layouts).
- Ensure interactive features work smoothly:
  - Tab 1: Interactive 4-corner picker, origin & X-axis picker, live overlay.
  - Tab 2: Live Frangi parameter sliders, ONNX model picker, interactive canvas brush (`Add Wire` / `Erase Wire` / `Mark Non-Heating Lead` / `Pan-Zoom`), brush radius slider, 10-step Undo/Redo stack, training patch export.
  - Tab 3: Draggable/rotatable ROI bidirectionally synced with numeric edit fields (guarded against callback loops), toggleable 2D Gaussian heat map, $P(T)$ and $P(t)$ plots, live metrics table.
  - Tab 4: Datum-aligned multi-HTR wire overlay with shared ROI box, normalization mode switcher, comparison curves, summary `uitable`, and CSV/PNG export.
- Wrap all callbacks in `try/catch` with `uialert`, and wrap heavy operations in `uiprogressdlg` with `onCleanup`.

### Milestone 5: End-to-End Verification & Hardening
- Implement `tests/test_ui_smoke.m` and `tests/run_all_tests.m`.
- Run full automated test suite if `matlab` CLI is available in the environment; otherwise run a thorough static audit across every `.m` file (syntax, `end` balance, package imports, handle lifecycle, edge-case guards, formula parity with `DESIGN_SPEC.md`).
- Resolve all issues found and update `PROGRESS.md` to 100% completion.

## Final Deliverable Report
When all milestones are complete, provide a concise summary containing:
1. Complete list of created files.
2. Verification results (MATLAB test execution output or static audit findings).
3. Exact commands for the user to launch `main_HTRBench` and run `tests/run_all_tests.m` locally.