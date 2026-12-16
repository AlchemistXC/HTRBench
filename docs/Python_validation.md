# HTRBench 3.0 ｜ 迁移与验证记录

## 旧工程を移行する ｜ 旧工程迁移

在原 MATLAB 仓库根目录执行。使用可信 MAT 工程和全新目录。桥接程序不改写 MAT。

```matlab
addpath('tools')
export_python(fullfile('data','sample.mat'),fullfile('output','sample_exchange'))
```

旧リポジトリで上記を実行し、Python 版で「開く」から exchange.json を選択します。PNG を同じフォルダーに置きます。試料数、画像、校正値、発熱線長、回路、時系列の点数を照合し .htr に保存します。既存の銅板温度は測点未確認です。対応位置を確認してから「銅板の熱特性」を設定します。

用 Python 版「開く」选择 exchange.json，保留同目录 PNG。核对样品数量、尺寸、总线长、支路、时间轴及测点，另存 .htr。旧工程单路板温不会复制成六路。重新提取会重建图链，需复核支路。旧界面状态和可执行对象不迁入。

## 命令行复现

在根目录执行 PowerShell 命令。首次启动会创建本地环境。

```powershell
.\Start_HTRBench.cmd --demo --save output/demo.htr --report output/demo_report
.\Start_HTRBench.cmd --tp-demo --save output/training.htr --tp-report output/training_report
.\Start_HTRBench.cmd output/training.htr --tp-report output/reopened
.\.venv\Scripts\python.exe -m pytest python -q
```

多区域批处理使用 UTF-8 JSON 数组，单位为 mm 与度。示例保存为 regions.json。

```json
[{"name":"A","center":[0,0],"size":[40,40],"angle":15},{"name":"B","center":[15,0],"shape":"circle","size":[30,30]}]
```

```powershell
.\Start_HTRBench.cmd output/demo.htr --batch regions.json --report output/batch
```

在完整仓库内可复测并生成离线包。使用 Windows x64、CPython 3.13 和干净的依赖目录。

```powershell
matlab -batch "run('tests/run_all_tests.m')"
.\.venv\Scripts\python.exe -m pip download --only-binary=:all: -r python/requirements-win313.txt -d output/offline/wheels
.\.venv\Scripts\python.exe tools/package_python.py
```

## 原始文件对照

在解压的离线包根目录执行下面的练习命令。用现场工程和对应的原始 CSV 目录替换示例路径后，也可用于现场对照。输出目录应与原始文件目录分开。

```powershell
.\Start_HTRBench.cmd TP_demo/after.htr --tp-report output/checked --logger-dir TP_demo
```

核查 verification.csv 中的 basis。external 表示外部文件，archive 表示工程中的原件。consistent 表示源文件、归档时序、核查位置、几何线长和温升结果相符。incomplete 表示有缺项，如记录未到 100 °C 或未提取走线。source error 表示原件缺失、文件摘要或通道时序不同。mismatch 表示独立计算与保存结果不同。后两类会使外部校验命令返回非零状态。单条记录的数据一致性不能证明采集设备、标定或实放位置准确。

3.0.1 新增独立核查测试，覆盖 CP932 原始文件、毫秒与开尔文换算、非等间隔、摘要变化、错配、传感器复用、另存复算，以及几何重投影后历史记录的再次出图。

## 验收范围

- MATLAB R2026a 原测试 41 项通过。下表按行为对应，两套用例的分组和参数数量不同。Python 另含 TP、归档和统计退化测试。
- 演示 MAT 通过文件桥转换，两件线长 726、782 mm，各 61 个采样点。三种模式逐列对照 MATLAB 在 20 °C、120 s 的 CSV，绝对容差 1e−9。演示 1 线长 80 mm，P_ROI 6.61157025 W，P_diffused 4.77269567 W。并联案例 24.3 W。8 W × 0.7 的掩膜内积分为 5.6 W，误差小于 1e−6 W。
- 水平、斜线、正弦和闭环在无噪声及 0.012 噪声下各自满足误差小于 2%。合成长度精度不能替代实物验证。
- 合成试验含一次预备和 15 次正式通电。每次 6 个位置，正式合计 90 个观测。两个温升指标各形成 18 个配对差。不同装配、几何版本或评价窗口分开统计。
- 现场复核需要同一装配的标定图、独立检查尺寸、实放记录和原始 Logger。未验证实物打印、带电台架和跨产品精度。程序不操作电源，未附 ONNX 训练模型。

## 原 41 项与 Python 行为对应

| MATLAB 文件 | 原用例 | Python 测试 |
|---|---|---|
| test_batch.m | testMultipleROIHeadlessBatch | test_comparison_and_batch |
| test_carrier_calibration.m | testRoundedIrregularCarrier | test_carrier |
| test_carrier_calibration.m | testTwoArbitraryReferencesSetScale | test_calibration |
| test_carrier_calibration.m | testProjectiveQualityCheck | test_calibration |
| test_carrier_calibration.m | testInternalReferenceRetainsFullCarrier | test_internal_reference_and_cold |
| test_carrier_calibration.m | testCarrierFailureIsExplicit | test_carrier |
| test_carrier_calibration.m | testExamplePhotoExcludesLeadWires | test_carrier |
| test_models_and_io.m | testDefaults | test_roundtrip |
| test_models_and_io.m | testDemoAndRoundTrip | test_roundtrip |
| test_models_and_io.m | testCSVImport | test_mapping |
| test_models_and_io.m | testChineseCSVAndTrainingPatches | test_brush_and_patches + test_mapping |
| test_models_and_io.m | testJapaneseUnitsAndManualColumnMapping | test_mapping |
| test_physics_rt.m | testResistanceModes | test_rt_and_pwm |
| test_physics_rt.m | testSeriesParallelAndPWM | test_rt_and_pwm |
| test_physics_rt.m | testLoggerEnergyAndCopper | test_copper_time |
| test_physics_rt.m | testIrregularCopperSamplesAndParameterGuards | test_copper_time |
| test_physics_rt.m | testParallelROIResistanceAllocation | test_parallel |
| test_physics_rt.m | testOneNodeThermalODE | test_ode |
| test_roi_and_compare.m | testRotatedSymmetry | test_quadrants |
| test_roi_and_compare.m | testDatumAndNormalization | test_comparison_and_batch |
| test_roi_and_compare.m | testCirclePolygonAndDensityUnits | test_heat_and_preview + test_clipping |
| test_roi_and_compare.m | testQuadrantImbalanceSigns | test_quadrants |
| test_ui_smoke.m | testFourTabDemoAndReport | test_tabs_and_metrics + test_comparison_and_batch |
| test_ui_smoke.m | testComparisonFormattingAndUncalibratedFields | test_tabs_and_metrics + test_unscaled_crop |
| test_ui_smoke.m | testDemoExtractionAndRecalibration | test_single_and_rebuild |
| test_ui_smoke.m | testSingleHTRAnalysis | test_single_and_rebuild |
| test_ui_smoke.m | testTwoReferenceScaleUI | test_single_and_rebuild |
| test_ui_smoke.m | testEditedMaskRebuildsOnAnalysisAndSave | test_single_and_rebuild |
| test_v2_geometry_thermal.m | testRotatedRectangleAndCircleExact | test_clipping |
| test_v2_geometry_thermal.m | testConcavePolygonMultipleEntries | test_clipping |
| test_v2_geometry_thermal.m | testPolygonRotationChangesClipping | test_clipping |
| test_v2_geometry_thermal.m | testQuadrantPowerAtExactAxes | test_quadrants |
| test_v2_geometry_thermal.m | testMaskedDiffusionConservesSourcePower | test_heat_and_preview |
| test_v2_geometry_thermal.m | testPreviewAgreesWithFullMetrics | test_heat_and_preview |
| test_v2_geometry_thermal.m | testDirtyTopologyBlocksSaveUntilRebuilt | test_roundtrip |
| test_vision_length.m | testCoordinateRoundTrip | test_calibration |
| test_vision_length.m | testPerspectiveRectification | test_calibration |
| test_vision_length.m | testSyntheticWireLengths | test_length |
| test_vision_length.m | testBrush | test_brush_and_patches |
| test_vision_length.m | testColdLeadAndGridConservation | test_internal_reference_and_cold |
| test_vision_length.m | testONNXGuard | test_brush_and_patches |
