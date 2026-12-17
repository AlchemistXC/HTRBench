HTR长宽：274*659mm

# HTRBench

HTRBench 用于分析平面座椅加热器的布线、局部电热与铜板温升。Python 桌面版采用日语界面，保留 MATLAB 版供既有项目复核。

## Python 3.0.1 桌面版

[下载 Windows x64 离线包和 SHA-256 校验文件](https://github.com/AlchemistXC/HTRBench/releases/tag/v3.0.1)

本版为预发布版。六板演示使用合成数据，现场定位精度和温升结果仍需用同一装配的照片及 Logger 原始记录验证。新版工程会收录完整的原始 CSV，分享前请检查未映射列。

Windows x64 安装 Python 3.13 x64 后，双击 [Start_HTRBench.cmd](Start_HTRBench.cmd)。首次运行自动创建项目专用环境。离线包请全部解压，保留 output/offline/wheels 目录。只下载源代码时首次安装需要联网。

点击 **TP デモ** 查看六块 40 × 40 mm 铜板、标尺和 16 次合成通电记录。点击 **デモを読み込む** 查看单件和多件电热分析。

[中文上手指南](docs/Python_guide_zh.md) · [日本語操作ガイド](docs/Python_guide_ja.md) · [验证和迁移](docs/Python_validation.md) · [试验评审](docs/TP_review_zh.md)

![六板 TP 合成数据示例](docs/screenshots/python_tp.png)

## MATLAB V2.0

**[HTRBench V2.0 操作、参数与算法手册（中文 PDF）](output/pdf/HTRBench_V2_Complete_Manual_ZH.pdf)** 共 34 页。第 3 至 16 页按日语界面截图讲解操作，第 17 至 28 页给出计算公式，第 29 至 34 页提供复算示例、验证结果、排查表和参数索引。

基础原理见 [界面与算法说明 PDF](output/pdf/HTRBench_UI_Algorithms_Guide.pdf)；四页当前截图和新增公式见 [V2.0 工程补充说明 PDF](output/pdf/HTRBench_V2_Engineering_Addendum.pdf)。计算要求以 [设计规范第 8 节](DESIGN_SPEC.md) 为准。

### 运行 MATLAB 版

需要 MATLAB R2023b 或更新版本及 Image Processing Toolbox；本项目已在 R2026a 验证。在 MATLAB 中将当前文件夹切换到本仓库，运行：

```matlab
main_HTRBench
```

首次使用可点击顶部 **「デモを読み込む」**，查看两个示例 HTR 的标定、走线、ROI 分析与比较。单个 HTR 也能在 **「3 解析」** 中独立分析。

## 自己的照片

1. 点击 **「HTRを追加」**，在 **「1 校正」** 点击 **「写真を読み込む」**。程序会自动识别无纺布载体轮廓，以绿色边线显示。背景复杂时可点击 **「載体輪郭を手動修正」** 绘制多边形轮廓。
2. 在载体平面上任选两段实物长度已知的线段，分别输入毫米长度，然后点击 **「基準線 2 本を指定」**，依次点击每段的两个端点。两段不必垂直。
3. 对正面、透视很弱的照片，点击 **「2 本の距離で尺度を自動設定」**。程序用两段距离估计统一比例尺并显示两段的误差；它不会凭两段距离猜测透视。载体宽高按轮廓的外接尺寸显示。
4. 对有明显透视的照片，选择实物上一个**宽和高均已知的矩形参考区域**（可在载体内部），输入其宽、高，点击 **「四点を指定・再指定」**，依次点左上、右上、右下、左下，再点击 **「四点で透視補正を実行」**。程序保留参考区域外的载体，并用两段长度检查结果；误差超过 5% 时会提示重选四点。圆角或异形载体的外轮廓不能充当矩形参考四角。
5. 校正后点击 **「原点とX軸を指定」**，在图上点物理原点和 X 轴正方向。多件 HTR 比较时应使用同一物理基准。
6. 在 **「2 配線抽出」** 点击 **「Frangi 抽出を実行」**，用画笔修正发热丝与非发热引线，再点击 **「配線トポロジーを作成」**。右键擦除，滚轮以指针为中心缩放，Ctrl+Z/Ctrl+Y 撤销和重做，数字键 1/2 切换画笔。编辑后进入分析页会自动重建图链。本地 ONNX 分割需要 Deep Learning Toolbox 和用户提供的模型，属可选功能。
7. 在 **「3 解析」** 设置铜板 ROI 的形状、尺寸、位置和角度。矩形、圆形可在图上移动和缩放；点击 **「多角形 ROI を画像上に描く」** 可指定异形测点。右侧输入电压、20°C 额定功率、PWM 等参数。Logger CSV 会先显示前五行，允许确认列和单位后导入；铜板温度、质量与散热热阻输入齐全后才显示 `Q_Cu`。
8. 如需比较，在左侧勾选多个 HTR，打开 **「4 比較」** 选择比较条件与基准 HTR。点击 **「レポート一式を出力」** 导出未经界面舍入的 CSV、PNG 与可直接打印为 PDF 的独立 HTML；顶部 **「保存 .mat」** 保存工程。

`P_ROI` 是 ROI 内加热丝自产电功率，`P_diffused` 是热扩散后的等效功率，`Q_Cu` 是由温升反演的铜板吸热率。三者均以 W 独立报告。

## 批量处理

在 MATLAB 中用同一个已保存的工程计算多个测点，无需打开界面：

```matlab
roiA = model.ROISpec('name',"Center",'centerMM',[0,0]);
roiB = model.ROISpec('name',"Offset",'centerMM',[20,0]);
result = htrbench.runBatch(fullfile(pwd,'my_project.mat'), ...
    [roiA,roiB],fullfile(pwd,'reports'));
```

`reports` 内每个 ROI 有独立 CSV、PNG、HTML，并有 `HTR_batch_summary.csv` 汇总。HTML 是单文件，包含内嵌 SVG 曲线与走线图；浏览器选择“打印/保存为 PDF”即可分享。

## V2.0 计算口径

ROI 内线长和自产电功率按折线与旋转矩形、圆形或多边形的解析交段计算，不再用固定步长采样。`P_diffused` 使用载体掩膜内源点归一化高斯扩散，保证代理场的离散能量守恒；它仍不是温度实测或真实铜板吸热量。比较表的数值仅在界面舍入，导出 CSV 保留计算结果。

## 标定限制

平整载体满足平面变换前提，但两个任意方向的已知长度只能确定统一比例尺，不能唯一确定任意投影变换。三组有实物坐标的非共线对应点可求仿射变换；一般透视变换需要四组有实物坐标的对应点。自动轮廓识别依赖载体与背景有足够对比度，复杂照片应检查绿色轮廓并手动修正。

## 测试

在仓库根目录运行：

```text
matlab -batch "run('tests/run_all_tests.m')"
```

`htr_photo_generated.png` 是合成示例照片，仅用于演示界面和轮廓识别，没有真实物理尺寸或测量真值。
