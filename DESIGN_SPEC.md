# HTRBench: Automotive Seat Heater (HTR) Layout & Thermal Power Analyzer (MATLAB)

## 1. 项目定位与工程边界

### 1.1 核心目标
开发一款基于纯 MATLAB 代码的桌面工程分析软件 **HTRBench**，用于汽车座椅加热垫（HTR）的布局定量评测与多方案对比。软件实现以下完整工程闭环：
1. **图像标定与物理坐标系建立**：从 HTR 实拍照片中完成四点透视矫正，统一空间分辨率（如 $4\text{ px/mm}$），并基于座椅物理基准点（如 H-point 投影、前缘中点或定位孔）建立统一的物理毫米坐标系。
2. **加热丝提取与无偏线长测量**：采用“本地传统管状增强（Frangi/Hessian）+ 可选本地 ONNX 语义分割模型 + 交互式人工画笔精修”的混合视觉管线，将加热丝转换为带拓扑信息的向量骨架图，消除像素阶梯误差并区分发热丝与冷端非发热引线。
3. **电气拓扑与电阻-温度-功率耦合计算**：支持单串联与多并联支路；基于电阻占比法计算单位长度电阻、$R(T)$ 曲线（支持线性温度系数 $\alpha$、多项式、实测表 `pchip` 插值）、多电压对比（$13.5\text{ V}$ / $48\text{ V}$ / 自定义）及 PWM 占空比修正；支持导入实测 Logger CSV 计算时域功率 $P(t)$ 与累计能量 $E(t)$。
4. **铜板 ROI 局部发热与热扩散评测**：支持自定义测量区域（默认 $40 \times 40\text{ mm}$ 铜板，支持矩形/圆形/多边形与任意旋转角），输出区域内线长、电阻、自产电功率、面功率密度、周边影响环（$50/60/80\text{ mm}$）、四象限偏心率、最近丝距 $d_{\min}$、内部均匀度 CV，以及经 2D 高斯热扩散核卷积后的等效热流分布。
5. **多 HTR 物理对齐对比与报告导出**：按各 HTR 的物理基准原点对齐，将同一铜板位置映射到多个样本上，支持三种归一化基准对比，并一键导出工程文件（`.mat`）、指标汇总表（`.csv`）、高清图表（`.png`）以及可用于后续训练本地 U-Net 的标注数据块（Training Patch）。

### 1.2 物理概念边界（严禁混淆）
软件所有输出字段、图表标题与导出列名必须严格区分两个物理量：
- **局部自产电功率（Local Generated Electrical Heat, $P_{\mathrm{ROI}}$）**：铜板投影范围内加热丝自身产生的焦耳热功率，仅依赖走线布局、电路拓扑与电气参数即可高精度计算。
- **等效扩散热流 / 铜板净吸热功率（Diffused Surface Heat / Net Heat Flow into Copper Plate, $P_{\mathrm{diffused}}$ 或 $\dot{Q}_{\mathrm{Cu}}$）**：考虑基材横向导热、覆盖层及散热损失后的传热表征，依赖标定参数（$\sigma_{\mathrm{mm}}, \eta$）或实测温升/冷却曲线反演。

---

## 2. 技术栈与硬性架构约束

- **目标版本**：MATLAB R2026a，严格兼容 Windows 与 macOS（所有路径拼接必须使用 `fullfile`，禁止硬编码 `\` 或 `/`）。
- **工具箱依赖与降级策略**：
  - 核心依赖：`Image Processing Toolbox`（用于 `fitgeotform2d`, `imwarp`, `fibermetric`, `bwskel`, `imgaussfilt`, `images.roi.*`）。
  - 可选增强：`Deep Learning Toolbox`（仅用于本地 `.onnx` 模型推理）、`Signal Processing Toolbox`（用于 `sgolayfilt` 铜板温升平滑求导）。若可选工具箱缺失，代码必须在运行时优雅降级并给出清晰提示，**严禁在启动或主流程中崩溃**。
- **绝对禁止 `.mlapp`**：所有界面必须由纯文本 `.m` 文件编写（使用 `uifigure`, `uigridlayout`, `uitabgroup`, `uiaxes`, `uitable`），严禁生成二进制 `.mlapp` 文件。
- **严格 MVC 分层与无头可测性**：`+model`, `+vision`, `+physics`, `+io` 四个核心包绝对禁止依赖任何 `uifigure` 或图形窗口句柄，必须能在无 GUI 环境下（`matlab -batch`）独立运行并通过全部单元测试。
- **规范物理单位制**：所有内部空间几何数据统一使用毫米（$\text{mm}$）；电气与热力学物理量统一采用国际单位制（$\text{V}, \text{A}, \Omega, \text{W}, \text{J}, ^\circ\text{C}, \text{s}$），面功率密度展示时同时提供 $\text{W/cm}^2$ 与 $\text{W/m}^2$。

---

## 3. 仓库目录结构与模块职责

```text
HTRBench/
├── DESIGN_SPEC.md                  % 本程序设计书
├── AGENTS.md                       % Codex 仓库级行为准则与防坑规范
├── CODEX_GOAL_PROMPT.md            % 目标模式启动提示词
├── PROGRESS.md                     % Codex 自主执行期间维护的进度与验收清单
├── main_HTRBench.m                 % 唯一入口：配置路径并启动 HTRMainApp
├── README.md                       % 日语界面的中文操作教程与标定边界
├── +model/
│   ├── HTRProject.m                % Handle类：管理 HTRItem 数组、全局共享 ROISpec、对比配置与工程元数据
│   ├── HTRItem.m                   % Handle类：单个 HTR 对象（原图、正射图、标定、掩膜、拓扑图、电路、实测数据、热参数）
│   ├── CalibrationSpec.m           % Value类：4角点像素、物理宽高(mm)、pxPerMm、原点像素、X轴偏角、tform
│   ├── WireGraph.m                 % Value类：边集合结构（edgeID, ptsMM, lengthMM, branchID, isHeating）及统计属性
│   ├── CircuitSpec.m               % Value类：电路拓扑、支路参数、V_rated、P20_W、R20_ohm、PWM占空比、R(T)模型
│   ├── ROISpec.m                   % Value类：名称、形状(rect/circle/poly)、中心(mm)、尺寸(mm)、旋转角(deg)、外围环尺寸
│   └── ThermalData.m               % Value类：实测 Logger 时间序列（t_s, V_V, I_A, T_wire_C, T_cu_C）及热反演参数
├── +vision/
│   ├── rectifyHTRImage.m           % 4点透视矫正至固定 pxPerMm，以及像素(u,v)与物理基准系(X_mm,Y_mm)双向变换工具
│   ├── extractWireClassical.m      % 颜色通道分离 + 光照均匀化 + fibermetric(Frangi) + 自适应阈值 + 形态学清理
│   ├── extractWireONNX.m           % 本地 ONNX 语义分割推理器（512x512 重叠切块推理与概率融合）
│   ├── editMaskBrush.m             % 无状态掩膜编辑工具（折线/圆形增删发热丝、涂抹冷端非发热区域、支持 Undo 栈）
│   ├── skeletonToWireGraph.m       % bwskel 骨架化 -> 节点/边图分解 -> 闭环处理 -> reducepoly 无偏弧长 -> 冷端标记
│   └── computeLineDensityGrid.m    % 将 WireGraph 栅格化到物理毫米网格（线密度图与线热源图）
├── +physics/
│   ├── evalResistance.m            % R(T) 计算器：支持 linear / poly / table(pchip)
│   ├── computePowerVsTemp.m        % 全 HTR 与 ROI 的 R(T), I(T), P(T) 曲线（支持串/并联、多电压与 PWM）
│   ├── computePowerVsTime.m        % 实测 CSV 驱动的 P(t), E(t) 计算，以及可选一阶集中参数 ODE 热预览
│   ├── estimateCopperHeatFlow.m    % 可选模块：基于 Savitzky-Golay 平滑与冷却热阻 R_loss 反算铜板净吸热功率
│   ├── computeGaussianHeatMap.m    % 2D 高斯横向热扩散卷积（imgaussfilt，参数 sigma_mm 与传递系数 eta）
│   ├── evaluateROIMetrics.m        % 铜板 ROI 全套指标（精确子线段裁剪、多环、四象限、d_min、内部 CV、扩散功率）
│   └── compareHTRs.m               % 多 HTR 物理基准对齐 + 3 种归一化对比模式 + 综合差异表生成
├── +io/
│   ├── saveProject.m               % 保存 HTRProject 至 .mat（带版本号 schemaVersion）
│   ├── loadProject.m               % 读取并校验 .mat 工程文件
│   ├── importLoggerCSV.m           % 容错 CSV 读取器（自动匹配中英文常见列名）
│   ├── createDemoProject.m         % 合成数据生成器：一键生成 2 块差异化仿真 HTR 用于端到端测试与演示
│   ├── exportTrainingPatch.m       % 导出正射图 + 人工精修二值掩膜（供后续训练本地 U-Net）
│   └── exportComparisonReport.m    % 导出对比汇总表（CSV）与核心曲线/叠加图（高分辨率 PNG）
├── +ui/
│   ├── HTRMainApp.m                % 主窗口壳层：左侧项目树/图层控制 + 中间4Tab工作台 + 底部状态栏
│   ├── TabCalibration.m            % Tab 1：图像加载、4点标定、物理宽高、原点与 X 轴方向交互拾取
│   ├── TabExtraction.m             % Tab 2：算法预设调参、本地 ONNX 加载、画笔/橡皮/冷端刷与 10 步 Undo
│   ├── TabAnalysis.m               % Tab 3：电路与 R(T) 编辑、可拖拽旋转 ROI 双向同步、云图与 P(T)/P(t) 绘图
│   └── TabCompare.m                % Tab 4：基准对齐叠加热图、归一化基准切换、多曲线对比、指标表与导出
└── tests/
    ├── test_models_and_io.m        % 数据模型、工程存取、CSV 导入与 Demo 生成测试
    ├── test_vision_length.m        % 合成几何真值测试（水平/斜线/正弦/圆环，验证线长误差 < 2%）
    ├── test_physics_rt.m           % R(T) 三模式、串并联分配、13.5V/48V、PWM、CSV 能量积分与 ODE 验证
    ├── test_roi_and_compare.m      % 旋转 ROI、四象限对称/偏心、跨原点对齐与 3 种归一化模式测试
    ├── test_ui_smoke.m             % 程序化 UI 无报错启动、加载 Demo、切换 Tab 并安全关闭的冒烟测试
    └── run_all_tests.m             % 自动化测试总入口（返回清晰通过/失败统计及非零退出码）
```

---

## 4. 核心数据模型契约（`+model/`）

### 4.1 `CalibrationSpec`
- `movingPtsPx` ($4 \times 2$ double)：实物尺寸已知的矩形参考区域在原图中的 4 个点（左上、右上、右下、左下），不能拿异形载体外轮廓代替。
- `widthMM`, `heightMM` (double, $>0$)：四点参考区域的实际物理宽高（mm）；在双距离尺度模式下是图像的物理宽高。
- `referencePairsPx` ($4 \times 2$ double) 与 `referenceDistancesMM` ($1 \times 2$ double)：两段不要求垂直的实测参考线及长度。
- `method` (`"projective"` | `"scale"`)：四点透视或双距离统一尺度重采样。`scaleMismatchPct` 记录两段参考线的最大相对偏差；`outputOffsetPx` 记录透视输出视野的原点；`rectifiedSizePx` 记录实际输出图尺寸。热流栅格必须覆盖 `rectifiedSizePx` 指定的完整正射图，而不是只覆盖内部四点参考矩形。
- `pxPerMm` (double, 默认 `4.0`，即 $0.25\text{ mm/px}$)：正射图统一空间采样率。
- `originPx` ($1 \times 2$ double)：正射图上的物理基准原点像素坐标（默认正射图几何中心）。
- `xAxisAngleDeg` (double, 默认 `0.0`)：正射图坐标系下物理 X 轴正方向的偏转角。
- `tform` (`projtform2d` 或 `[]`)：缓存的透视变换对象。
- `isCalibrated` (logical)：标定完成标志。

### 4.2 `WireGraph`
- `edges` (struct 数组或 `table`)，每条边包含：
  - `edgeID` (int32)
  - `ptsMM` ($N \times 2$ double)：基准对齐物理坐标系下的有序折线顶点。
  - `lengthMM` (double)：经去锯齿简化后的精确几何弧长。
  - `branchID` (int32, 默认 `1`)：所属并联支路编号。
  - `isHeating` (logical, 默认 `true`)：`false` 表示冷端引线、端子或焊片区域（显示为灰色，不计入发热电阻与功率）。
- 派生只读属性/方法：
  - `totalHeatingLengthMM()`：所有 `isHeating == true` 边的总长。
  - `branchHeatingLengthMM(branchID)`：指定支路有效发热总长。
  - `endpointCount`, `branchpointCount`, `disconnectedComponentCount`：用于 UI 底部状态栏的连通性健康检查。

### 4.3 `CircuitSpec`
- `topology` (string)：`'series'`（默认）或 `'parallel'`。
- `T_ref_C` (double, 默认 `20.0`)：额定参考温度（$^\circ\text{C}$）。
- `V_rated_V` (double, 默认 `13.5`)：额定工作电压（常用 $13.5\text{ V}$ 或 $48\text{ V}$）。
- `V_eval_list_V` (double 向量, 默认 `[12.0, 13.5, 14.4]`)：对比绘图电压序列。
- `P20_W` (double, 默认 `60.0`)：$20^\circ\text{C}$ 下额定总功率（$\text{W}$）。
- `R20_ohm` (double, 默认 `NaN`)：若为 `NaN`，自动由 $R_{20} = V_{\mathrm{rated}}^2 / P_{20}$ 反算；若为并联多支路，则支持 `branchR20_ohm`（向量）或按各支路单位长度电阻比例自动分配。
- `dutyCycle` (double, 范围 $(0, 1]$, 默认 `1.0`)：PWM 占空比 $D$。
- `rtMode` (string)：`'linear'` | `'poly'` | `'table'`。
- `alpha_per_C` (double, 默认 `0.002`)：线性模式电阻温度系数（$1/^\circ\text{C}$）。
- `polyCoeffs` (double 向量, 默认 `[0.002, 0]`)：多项式模式系数 $[a_1, a_2, \dots]$。
- `tableT_C`, `tableR_ohm` (double 向量)：实测电阻-温度查表数据。

### 4.4 `ROISpec`
- `name` (string, 默认 `"CopperPlate_40x40"`)
- `shape` (string)：`'rect'` | `'circle'` | `'poly'`。
- `centerMM` ($1 \times 2$ double, 默认 `[0, 0]`)：在基准物理坐标系下的中心位置。
- `sizeMM` ($1 \times 2$ double, 默认 `[40, 40]`)：矩形的 $[W, H]$ 或圆形的 $[D, D]$。
- `angleDeg` (double, 默认 `0.0`)：逆时针旋转角度（deg）。
- `polyVerticesMM` ($M \times 2$ double)：仅当 `shape == 'poly'` 时使用。
- `ringSizesMM` (double 向量, 默认 `[50, 60, 80]`)：用于评估周边加热丝热影响的同心外环边长/直径。

### 4.5 `ThermalData` & `HTRItem`
- `ThermalData` 保存实测 CSV 数据（`t_s`, `V_V`, `I_A`, `T_wire_C`, `T_cu_C`, `T_amb_C`），以及等效扩散参数（`sigma_mm` 默认 `8.0`, `eta_transfer` 默认 `0.65`）、可选集中参数热模型（`C_th_J_K`, `R_th_K_W`）和铜板反演参数（`m_cu_kg`, `cp_cu_J_kgK` 默认 `385`, `R_loss_K_W`）。
- `HTRItem` 聚合单个 HTR 的 `id`, `name`, `colorRGB`, `selectedForCompare`, `rawImage`, `rectifiedImage`, `wireMask`, `nonHeatingMask`, `padMask`, `calibration`, `wireGraph`, `circuit`, `thermal`；另保存原图与正射图的 `rawCarrierMask`, `carrierMask` 以及外接宽高 `carrierSizeMM`。

---

## 5. 核心算法与物理数学规范

### 5.1 透视矫正与物理坐标系映射 (`+vision/rectifyHTRImage.m`)
**扩展验收规则（平整的圆角或异形载体）**：载体轮廓不能当作矩形四角。载入照片后，先以背景差异、连通域和形态学自动分割载体，保存原图及校正图的二值轮廓；识别失败必须显式提示。用户可在载体上指定任意两段参考线及各自实测长度。若没有其他几何约束，只能根据两段线估计统一比例尺，并报告两段比例差；不得把两段线假定为正交，也不得声称由此恢复了任意透视。此模式输出按毫米比例重采样的图像，载体宽高从分割轮廓的包围盒计算。若需要透视校正，用户另外指定一个实物宽高已知的四点矩形参考区域（例如载体上的标记），应用程序计算投影变换、预览结果，并用两段参考长度核验；偏差超过 5% 时应要求重选四点。保留原来的四点透视模式，以兼容旧工程。
1. 给定 4 个角点 `movingPtsPx` 与物理尺寸 $[W_{\mathrm{mm}}, H_{\mathrm{mm}}]$，构建目标像素角点：
   $$\text{fixedPtsPx} = \begin{bmatrix} 0 & 0 \\ W_{\mathrm{mm}} \cdot s_{\mathrm{px}} & 0 \\ W_{\mathrm{mm}} \cdot s_{\mathrm{px}} & H_{\mathrm{mm}} \cdot s_{\mathrm{px}} \\ 0 & H_{\mathrm{mm}} \cdot s_{\mathrm{px}} \end{bmatrix}$$
   其中 $s_{\mathrm{px}} = \text{pxPerMm}$。调用 `fitgeotform2d(movingPtsPx, fixedPtsPx, "projective")`。输出 `imwarp` 的 `OutputView` 必须包含载体及原图四角经投影后的完整范围；参考矩形可以位于载体内部，不能仅以参考矩形宽高裁切正射图。实际视野原点和尺寸分别保存在 `outputOffsetPx` 与 `rectifiedSizePx`。
2. 像素 $(u, v)$（$u$ 向右，$v$ 向下）至物理基准坐标 $(X_{\mathrm{mm}}, Y_{\mathrm{mm}})$（标准右手直角坐标系，$Y$ 向上）的双向映射：
   - 先平移并缩放至原点：$\Delta x = (u - u_0)/s_{\mathrm{px}}$，$\Delta y = -(v - v_0)/s_{\mathrm{px}}$。
   - 再按物理 X 轴偏角 $\theta = \text{xAxisAngleDeg}$ 做刚体旋转：
     $$\begin{bmatrix} X_{\mathrm{mm}} \\ Y_{\mathrm{mm}} \end{bmatrix} = \begin{bmatrix} \cos\theta & \sin\theta \\ -\sin\theta & \cos\theta \end{bmatrix} \begin{bmatrix} \Delta x \\ \Delta y \end{bmatrix}$$
   - 提供成对的静态/独立转换函数 `pxToPhysicalMM` 与 `physicalMMToPx`，保证任意点往返转换误差 $< 10^{-9}\text{ mm}$。

### 5.2 本地加热丝视觉提取管线
1. **传统管状增强主线 (`extractWireClassical.m`)**：
   - 色彩通道选择：支持 `'gray'`, `'R'`, `'G'`, `'B'`, 以及 CIELAB 的 `'L'`, `'a'`, `'b'`（利用 `rgb2lab` 分离彩色加热丝与无纺布底布）。
   - 光照平坦化（可选）：`imflatfield` 消除顶部光照不均，配合 `adapthisteq` 增强局部对比度。
   - 多尺度 Frangi 管状增强：调用 `fibermetric(I, thicknessPxRange, 'ObjectPolarity', polarity, 'StructureSensitivity', sens)`，将细长线状结构响应最大化，抑制大面积阴影和纹理噪声。
   - 分割与清理：`imbinarize(F, 'adaptive', 'Sensitivity', binSens)` $\to$ `bwareaopen(BW, minAreaPx)` $\to$ `imclose(BW, strel('disk', closeRadiusPx))` $\to$ 与 `padMask` 取交集（如已定义）。
2. **本地 ONNX 分割模型扩展 (`extractWireONNX.m`)**：
   - 接受用户指定的本地 `.onnx` 模型路径（例如后续用 U-Net + clDice 训练导出的二分类模型）。
   - 采用 $512 \times 512$ 滑窗切片（相邻块重叠 $64\text{ px}$ 并在重叠区线性加权融合），使用 `importNetworkFromONNX` + `predict` 输出全图概率图并按阈值转为二值掩膜。
   - 若系统未安装 Deep Learning Toolbox，抛出明确友好的自定义异常 ID（如 `HTRBench:MissingToolbox`），UI 层自动拦截提示用户回退到传统模式。
3. **交互精修与数据沉淀 (`editMaskBrush.m`, `exportTrainingPatch.m`)**：
   - 支持 4 种画笔状态：`AddWire`（补断线）、`EraseWire`（擦除误检缝线）、`MarkNonHeating`（标记冷端引线/端子）、`EraseNonHeating`。
   - 所有编辑封装为纯函数返回新掩膜，UI 维护至少 10 步深度的 Undo/Redo 栈。
   - 一键导出当前正射图与精修掩膜至指定文件夹（`img_xxxx.png` 与 `mask_xxxx.png`），天然积累本地微调数据集。

### 5.3 骨架拓扑与无偏弧长计算 (`skeletonToWireGraph.m`)
1. 骨架提取：`SK = bwskel(BW, 'MinBranchLength', minBranchPx)`。
2. 图分解：检测交叉点 `B = bwmorph(SK, 'branchpoints')` 和端点 `E = bwmorph(SK, 'endpoints')`。
   - 断开交叉点（将其 8 邻域相连的分支各自追踪为独立像素链，并在链首尾补回交叉点像素确保几何连续）。
   - 单独处理无端点且无交叉点的**闭合环路**（通过寻找剩余未访问连通分量，任选一点破环追踪并首尾闭合）。
3. **消除 Freeman 阶梯高估误差**：
   - 将每条像素链转换为物理坐标 `ptsMM`。
   - 使用 Douglas-Peucker 折线简化 `reducepoly(ptsMM, tolMM)`（默认容差 `tolMM = 0.15 mm`，约 $0.6\text{ px}$；若版本不支持则退化为轻量滑窗平滑 + 自定义 Ramer-Douglas-Peucker 实现）。
   - 弧长计算：$L_i = \sum_{k=1}^{M-1} \| \mathbf{p}_{k+1} - \mathbf{p}_k \|_2$。
   - **验收指标**：在 $4\text{ px/mm}$ 分辨率下，对合成水平线、$45^\circ$ 斜线、正弦蛇形线和圆形闭环的提取长度误差必须严格小于 $2\%$。
4. 冷端判定：计算每条边采样点落在 `nonHeatingMask` 内的比例，若 $> 50\%$ 则置 `isHeating = false`。

### 5.4 电气模型与电阻-温度-功率耦合 (`+physics/`)
1. **电阻-温度函数 (`evalResistance.m`)**：
   - 基准电阻：$R_{20} = \text{R20\_ohm}$（若为空则 $R_{20} = V_{\mathrm{rated}}^2 / P_{20}$）。
   - 三种模式：
     - `linear`：$R(T) = R_{20}\left[1 + \alpha(T - T_{\mathrm{ref}})\right]$
     - `poly`：$R(T) = R_{20}\left[1 + \sum_{k=1}^{n} a_k (T - T_{\mathrm{ref}})^k\right]$
     - `table`：`interp1(tableT_C, tableR_ohm, T, 'pchip', 'extrap')`
   - 合法性校验：计算得到的 $R(T)$ 必须严格 $> 0$，否则报错或截断警示。
2. **电阻占比法与串/并联分配 (`computePowerVsTemp.m`)**：
   - 设第 $b$ 条并联支路的有效发热总长为 $L_{\mathrm{heat},b} = \sum_{i \in b, \text{heating}} L_i$，该支路 $20^\circ\text{C}$ 电阻为 $R_{20,b}$，单位长度参考电阻 $r_{20,b} = R_{20,b} / L_{\mathrm{heat},b}$。
   - 任意给定温度 $T$（均匀温度场）或逐段温度 $T_i$（预留空间场接口）下，定义电阻倍率 $\gamma_b(T) = R_b(T) / R_{20,b}$，则第 $i$ 段的瞬时电阻为：
     $$R_i(T_i) = r_{20,b} \cdot L_i \cdot \gamma_b(T_i)$$
   - 支路总电阻 $R_b = \sum_{i \in b} R_i$，支路电流 $I_b = V / R_b$，考虑 PWM 占空比 $D$ 后，第 $i$ 段的等效平均功率为：
     $$P_i = D \cdot I_b^2 \cdot R_i$$
   - 整垫总功率 $P_{\mathrm{HTR}} = \sum_b D \cdot \frac{V^2}{R_b}$，区域自产功率 $P_{\mathrm{ROI}} = \sum_{i \in \mathrm{ROI}} P_i$。
   - 在单一串联且均匀温度、材质一致的常规场景下，自动退化等价于 $P_{\mathrm{ROI}}(T) = P_{\mathrm{HTR}}(T) \cdot \frac{L_{\mathrm{ROI}}}{L_{\mathrm{total}}}$。
3. **时域功率、能耗与热预览 (`computePowerVsTime.m`, `estimateCopperHeatFlow.m`)**：
   - **CSV 实测驱动模式**：若 CSV 同时含 $V(t)$ 与 $I(t)$，优先以实测电功率 $P_{\mathrm{HTR}}(t) = V(t) I(t)$ 为总基准（最准确），并按电阻占比分配到 ROI；若仅含 $V(t)$ 与 $T_{\mathrm{wire}}(t)$，则通过 $R(T_{\mathrm{wire}}(t))$ 计算 $P_{\mathrm{HTR}}(t) = D \cdot V(t)^2 / R(T_{\mathrm{wire}}(t))$。累计能量由 `cumtrapz(t, P)` 求得。
   - **一阶集中热模型预览（可选）**：调用 `ode45` 求解：
     $$C_{\mathrm{th}} \frac{dT}{dt} = D \frac{V^2}{R(T)} - \frac{T - T_{\mathrm{amb}}}{R_{\mathrm{th}}}$$
   - **铜板实测反演工具（可选）**：当 CSV 包含铜板温升 $T_{\mathrm{cu}}(t)$ 时，利用 Savitzky-Golay 平滑求导（若无 Signal Processing Toolbox 则用局部二次多项式移动拟合替代）计算：
     $$\dot{Q}_{\mathrm{Cu}}(t) = m_{\mathrm{Cu}} c_{p,\mathrm{Cu}} \frac{dT_{\mathrm{Cu}}}{dt} + \frac{T_{\mathrm{Cu}}(t) - T_{\mathrm{amb}}}{R_{\mathrm{loss}}}$$

### 5.5 铜板 ROI 精细指标与 2D 热扩散 (`evaluateROIMetrics.m`, `computeGaussianHeatMap.m`)
1. **高精度子线段裁剪**：将 `WireGraph` 中每条有效发热边按步长 $\le 0.25\text{ mm}$ 细分为微小线段，取每段中点判断 `inpolygon`（矩形/多边形）或圆心距离 $\le r$（圆形），累加落入 ROI 内的长度 $L_{\mathrm{ROI}}$ 与对应电阻 $R_{\mathrm{ROI}}$，避免像素边界锯齿误差。
2. **输出指标集**：
   - `L_ROI_mm`：铜板投影内加热丝长度（$\text{mm}$）
   - `wireEntryCount`：穿越/进入铜板区域的独立加热丝根数统计
   - `R_ROI_ohm`：区域内发热丝电阻（$\Omega$）
   - `P_ROI_W`：指定温度/工况下区域自产电功率（$\text{W}$）
   - `eta_ROI_pct`：区域功率占整垫总功率百分比（$\%$）
   - `powerDensity_W_cm2` 与 `powerDensity_W_m2`：区域平均面功率密度
   - `ringTable`：同心周边扩展区（默认 $50 \times 50, 60 \times 60, 80 \times 80\text{ mm}$）的线长、功率及相对 $40 \times 40\text{ mm}$ 的增量
   - `d_min_mm`：铜板中心到最近有效加热丝的欧氏距离（$\text{mm}$）
   - `quadrantPower_W`：将 ROI 内子线段转换至铜板自身旋转局部坐标系 $(x', y')$ 后，统计 4 个象限 $[Q_1(\text{右上}), Q_2(\text{左上}), Q_3(\text{左下}), Q_4(\text{右下})]$ 的功率，并计算左右差 `LR_diff_pct` 与上下差 `TB_diff_pct`
   - `CV_internal`：在 ROI 内部栅格上计算高斯平滑后局部功率密度的变异系数 $\text{std}/\text{mean}$（反映受热均匀性）
   - `P_diffused_W`：对全图线热源网格 $Q_{\mathrm{line}}(x, y)$ 施加物理尺度高斯核（$\sigma_{\mathrm{px}} = \sigma_{\mathrm{mm}} \cdot s_{\mathrm{px}}$，`imgaussfilt`）并乘以传递比例 $\eta$，对 ROI 区域积分得到考虑周边横向导热的等效面传热功率。

### 5.6 多 HTR 物理对齐与三种归一化对比 (`compareHTRs.m`)
- 所有勾选对比的 `HTRItem` 均已将骨架映射到各自的物理基准原点，对比模块将同一个 `ROISpec` 投射到所有样本的同一物理坐标 $(X_{\mathrm{mm}}, Y_{\mathrm{mm}}, \theta)$ 上。
- 必须支持切换 3 种明确的对比归一化基准：
  1. `rated_20C`（按实际额定参数对比）：各 HTR 按自身配置的 $P_{20}, V, R(T)$ 曲线直接比较。
  2. `matched_instant_power`（匹配瞬时总功率，隔离布局差异）：将各 HTR 在评估温度/时刻的整垫总功率统一缩放至参考功率 $P_{\mathrm{ref}}$（默认 $60\text{ W}$），纯粹比较几何布局和电阻分布造成的局部差异。
  3. `matched_total_energy`（匹配累计输入能量，评价等效体感能耗）：在指定时间窗 $[0, t_{\mathrm{end}}]$ 内缩放各 HTR 功率曲线，使其总输入电能 $E_{\mathrm{input}}$ 相等，再比较 ROI 累计发热能量与峰值功率。

---

## 6. 界面 UI 架构与操作逻辑（`+ui/`）

### 6.1 总体窗口布局（纯代码 `uifigure` + `uigridlayout`）
窗口默认尺寸 `1440 x 880`，支持自由拉伸自适应：
- **顶部工具栏区（高度 `42 px`）**：新建工程、打开 `.mat`、保存 `.mat`、**一键加载合成演示工程（Load Demo Project）**、快速导出报告按钮。
- **左侧项目与图层面板（宽度 `240 px`）**：
  - HTR 样本列表（支持新增、复制、重命名、删除，以及复选框控制是否参与多 HTR 对比）。
  - 图层显隐复选框：原图/正射图、提取掩膜、骨架中心线、端点/交叉点高亮、冷端灰线、2D 高斯热流云图、基准坐标轴、ROI 铜板框。
- **中间主工作台（自适应宽，`uitabgroup` 包含 4 个 Tab）**：
  - **Tab 1：标定与对齐（Calibration）**：左侧显示自动或人工修正的异形载体轮廓、两段参考线和四点参考矩形；右侧输入两段长度或矩形宽高，执行尺度重采样或四点透视校正、检查参考长度误差，并设置物理原点和 X 轴。
  - **Tab 2：走线提取与精修（Extraction）**：中间叠加画布（鼠标左键绘制/擦除，支持滚轮缩放与平移）；右侧算法面板（传统 Frangi 参数滑块 + 可选本地 ONNX 模型选择、画笔模式单选组、画笔半径滑块、Undo/Redo 按钮、构建拓扑图按钮、导出训练样本块按钮）。
  - **Tab 3：单体 ROI 与热电分析（Analysis）**：上方左为正射图+热流云图+可交互拖拽/旋转的铜板 ROI（`drawrectangle`/`drawcircle`），上方右为实时指标表与回路/$R(T)$/扩散参数编辑器（支持 CSV 导入）；下方双图并排展示 $P(T)$（支持多电压曲线）与 $P(t)$ / $E(t)$ 曲线。ROI 拖拽与右侧 `(X, Y, W, H, Angle)` 数值框必须实现**防死循环的双向实时同步**。
  - **Tab 4：多 HTR 对齐对比（Compare）**：上方左为基准原点对齐后的多色走线叠加图 + 公共铜板框；上方右为归一化基准切换、多 HTR 的 $P_{\mathrm{ROI}}(T)$ / $P_{\mathrm{ROI}}(t)$ 对比曲线；下方为完整的多 HTR 指标对比 `uitable` 及一键导出 CSV/PNG 按钮。
- **底部状态栏（高度 `28 px`）**：实时显示当前 HTR 名称、分辨率（$\text{mm/px}$）、鼠标悬停物理坐标 $(X, Y)\text{ mm}$、以及骨架拓扑健康度提示（如总有效线长、断点数告警）。

### 6.2 防崩溃与交互安全规范
- 单个 HTR 在分析页可独立计算 ROI 指标，无需添加第二个样本。矩形、圆形及用户绘制的多边形铜板 ROI 均可指定尺寸、位置，且保存到工程。
- 所有 UI 回调必须包裹 `try ... catch ME`，异常时弹出 `uialert` 显示清晰错误原因，严禁让未捕获异常卡死界面。
- 耗时操作（`imwarp`, `fibermetric`, ONNX 推理, 报告导出）必须显示 `uiprogressdlg` 并用 `onCleanup` 确保异常时进度条必定关闭。
- 避免重复创建大量图形句柄导致卡顿：交互更新 ROI 或滑块时优先更新已有 `line`/`image` 对象的 `XData`/`YData`/`CData`。

---

## 7. 自动化测试与完成验收标准

1. **视觉线长精度测试 (`test_vision_length.m`)**：在程序内合成 $4\text{ px/mm}$ 的无噪及轻微加噪测试图，包含已知解析长度的水平线段、$45^\circ$ 对角线段、正弦蛇形曲线与封闭圆环；要求 `extractWireClassical` $\to$ `skeletonToWireGraph` 提取长度与理论真值的相对误差全部 $< 2.0\%$。
2. **电热物理公式测试 (`test_physics_rt.m`)**：
   - 验证 $13.5\text{ V}, P_{20} = 60\text{ W}, \alpha = 0.002/^\circ\text{C}$ 在 $80^\circ\text{C}$ 时 $R(80) = 3.402\ \Omega$、$P(80) \approx 53.5714\text{ W}$（容差 $< 10^{-3}$）。
   - 验证串联与双支路并联功率守恒（$\sum P_i = P_{\mathrm{HTR}}$）、PWM 占空比线性缩放、以及 CSV 能量梯形积分精度。
3. **ROI 与跨基准对齐测试 (`test_roi_and_compare.m`)**：
   - 验证 $40 \times 40\text{ mm}$ 铜板旋转 $0^\circ / 45^\circ / 90^\circ$ 下的四象限对称性与偏心率符号正确性。
   - 验证两块物理原点偏移不同的 HTR 在基准对齐后，同一 ROI 坐标提取出预期物理区域，且 3 种归一化模式数值符合解析解。
4. **UI 端到端冒烟测试 (`test_ui_smoke.m`)**：启动 `HTRMainApp('Visible', 'off')`（或无头测试模式），触发加载合成演示工程、遍历切换全部 4 个 Tab、更新 ROI 坐标与归一化模式、导出临时报告至 `tempdir`，最后无报错安全关闭释放资源。
