# HTRBench implementation progress

Target: MATLAB R2026a. A milestone is checked only after implementation and verification.

- [x] Milestone 1 — Project skeleton, models, I/O, demo, and model tests.
- [x] Milestone 2 — Rectification, classical and ONNX extraction, brush editing, topology, and wire-length tests.
- [x] Milestone 3 — Electrical and thermal physics, ROI metrics, comparison, exports, and physics tests.
- [x] Milestone 4 — Four-tab programmatic GUI and integrated workflows.
- [x] Milestone 5 — UI smoke test, complete test suite, and hardening.
- [x] Milestone 6 — Japanese UI labels, dialogs, charts, and comparison table headings.
- [x] Milestone 7 — Irregular-carrier recognition, two-reference scale calibration, checked projective correction, and single-HTR ROI workflow.
- [x] Milestone 8 — Full-canvas heat grid correction and illustrated UI/algorithm PDF.
- [x] Milestone 9 — V2.0 analytical ROI geometry, conservative masked diffusion, ROI cache, and stale-topology protection.
- [x] Milestone 10 — V2.0 calibration and extraction usability, responsive analysis metrics, and comparison readability.
- [x] Milestone 11 — V2.0 robust imports, reproducible batch work, and extended delivery reports.

## Verification log

- MATLAB R2026a CLI detected at D:/Tools/MATLAB/R2026a/bin/matlab.exe.
- Milestone 1: MATLAB R2026a ran tests/run_all_tests.m outside the sandbox; 3 passed, 0 failed, 0 incomplete. The sandbox cannot reach the license service.
- Milestone 2: MATLAB R2026a ran tests/run_all_tests.m; 6 passed, 0 failed, 0 incomplete. Horizontal, diagonal, sine, and closed-loop lengths each met the strict 2% limit with and without light noise.
- Milestone 3: MATLAB R2026a ran tests/run_all_tests.m; 11 passed, 0 failed, 0 incomplete. Electrical conservation, three R(T) modes, logger integration, rotated ROI symmetry, normalization, and report artifacts passed.
- Milestone 4: MATLAB R2026a ran tests/run_all_tests.m; 13 passed, 0 failed, 0 incomplete. Four tabs, demo loading, ROI synchronization, time curves, report export, and visual layout previews were verified. The demo extraction and recalibration flows also ran successfully.
- Milestone 5: MATLAB R2026a ran the full tests/run_all_tests.m suite; 21 passed, 0 failed, 0 incomplete. MATLAB Code Analyzer reported 0 messages across 46 .m files. Static checks found 0 .mlapp files, 0 UI calls in headless core packages, and 0 UTF-8 BOMs. All four tabs were rendered and visually inspected; temporary previews and MATLAB preferences were removed.
- Milestone 6: MATLAB R2026a ran the full tests/run_all_tests.m suite; 21 passed, 0 failed, 0 incomplete. MATLAB Code Analyzer reported 0 messages across 48 .m files. All four Japanese tabs were rendered and visually inspected. Dropdown display labels use Japanese while ItemsData, CSV field names, and error identifiers remain stable.
- Milestone 7: MATLAB R2026a ran the full tests/run_all_tests.m suite; 29 passed, 0 failed, 0 incomplete. MATLAB Code Analyzer reported 0 messages across 52 .m files. Static checks found 0 .mlapp files, 0 UI calls in headless core packages, and 0 UTF-8 BOMs. The rounded, irregular carrier test and the example HTR photo excluded the protruding lead wires; full-carrier projective output, measured-length quality checks, one-HTR analysis, and persisted masks passed. Calibration and analysis panels were visually inspected.
- Milestone 8: MATLAB R2026a ran the full tests/run_all_tests.m suite; 29 passed, 0 failed, 0 incomplete. MATLAB Code Analyzer reported 0 messages across 52 .m files. Static checks found 0 .mlapp files, 0 UI calls in headless core packages, and 0 UTF-8 BOMs. Internal four-point references now retain heat-grid coverage outside the reference rectangle; the regression test passed. The 17-page illustrated PDF contains four current UI screenshots, source-grounded methods and equations; all pages were rendered and visually inspected.
- Milestone 9: MATLAB R2026a ran the full tests/run_all_tests.m suite; 36 passed, 0 failed, 0 incomplete. MATLAB Code Analyzer reported 0 messages across 57 .m files. Exact ROI clipping handles rotated rectangles, circles, and concave polygons; source-normalized masked Gaussian diffusion conserves transferred power. The analysis tab reuses ROI-independent fields while dragging and updates curves on release. Edited masks mark topology stale; analysis/compare tab changes and UI save rebuild it, while headless save rejects stale topology.
- Milestones 10 and 11: MATLAB R2026a ran the full tests/run_all_tests.m suite; 41 passed, 0 failed, 0 incomplete. MATLAB Code Analyzer reported 0 messages across 65 .m files. Static audit found 0 .mlapp files, 0 UI calls in headless core packages, and 0 UTF-8 BOMs. Four current UI tabs and the self-contained HTML report were rendered and visually inspected. The eight-page V2.0 PDF supplement, containing four current screenshots and source-grounded equations, was rendered page by page. Logger mapping handles Japanese, Chinese, English, UTF-8 and Shift_JIS examples with unit conversions; irregular copper logger times and invalid thermal parameters are covered. Batch reports and exact unrounded CSV exports passed. Rotated polygon ROI clipping, point inclusion, and displayed/exported outlines now use the same geometry. No measured field accuracy or speed-up is claimed without representative physical data.

## Created files

- Root: main_HTRBench.m, README.md, PROGRESS.md, .gitignore, .gitattributes.
- Reference image: htr_photo_generated.png (synthetic example; no physical ground truth).
- Illustrated guide: output/pdf/HTRBench_UI_Algorithms_Guide.pdf (17 pages, four UI screenshots).
- V2.0 guide: output/pdf/HTRBench_V2_Engineering_Addendum.pdf (8 pages, four current UI screenshots); reproducible source in tools/build_v2_addendum.py and docs/screenshots/.
- +model: CalibrationSpec.m, CircuitSpec.m, HTRItem.m, HTRProject.m, ROISpec.m, ThermalData.m, WireGraph.m.
- +vision: calibrationError.m, computeLineDensityGrid.m, detectCarrier.m, editMaskBrush.m, estimateReferenceScale.m, extractWireClassical.m, extractWireONNX.m, physicalMMToPx.m, pxToPhysicalMM.m, rectifyHTRImage.m, skeletonToWireGraph.m.
- +physics: clipSegmentToROI.m, compareHTRs.m, computeGaussianHeatMap.m, computePowerVsTemp.m, computePowerVsTime.m, edgeLengthInROI.m, electricalState.m, estimateCopperHeatFlow.m, evalResistance.m, evaluateROIMetrics.m, pointInROI.m, prepareROIEvaluation.m, previewROIMetrics.m.
- +io: createDemoProject.m, exportComparisonReport.m, exportHTMLReport.m, exportTrainingPatch.m, importLoggerCSV.m, loadProject.m, readLoggerTable.m, saveProject.m, suggestLoggerColumns.m.
- +ui: comparisonColumnNames.m, drawDatumAxes.m, drawScaleBar.m, drawWireNodes.m, editBranches.m, formatComparisonTable.m, HTRMainApp.m, localizeError.m, mapLoggerColumns.m, promptText.m, TabAnalysis.m, TabCalibration.m, TabCompare.m, TabExtraction.m.
- +htrbench: runBatch.m.
- tests: run_all_tests.m, test_batch.m, test_carrier_calibration.m, test_models_and_io.m, test_physics_rt.m, test_roi_and_compare.m, test_ui_smoke.m, test_v2_geometry_thermal.m, test_vision_length.m.

## Local commands

- Launch: from the repository root in MATLAB R2026a, run main_HTRBench.
- Test: from the repository root in a shell, run matlab -batch "run('tests/run_all_tests.m')".
