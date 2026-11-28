"""Build the V2.0 supplement from verified UI captures and source formulas."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output" / "pdf" / "HTRBench_V2_Engineering_Addendum.pdf"
CAPTURES = ROOT / "docs" / "screenshots"
PAGE_W, PAGE_H = landscape(A4)
NAVY = colors.HexColor("#142a44")
BLUE = colors.HexColor("#087aab")
GRAY = colors.HexColor("#536779")
LIGHT = colors.HexColor("#edf3f6")

FONT = "STSong-Light"
for font_path in (Path("C:/Windows/Fonts/NotoSansSC-VF.ttf"),
                  Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttf")):
    if font_path.is_file():
        pdfmetrics.registerFont(TTFont("HTRNoto", str(font_path)))
        FONT = "HTRNoto"
        break
if FONT == "STSong-Light":
    pdfmetrics.registerFont(UnicodeCIDFont(FONT))


def text(pdf, x, y, value, size=11, color=NAVY):
    pdf.setFillColor(color)
    pdf.setFont(FONT, size)
    pdf.drawString(x, y, value)


def wrapped(pdf, value, x, y, width, size=10.5, leading=16, color=NAVY):
    line = ""
    for char in value:
        candidate = line + char
        if pdfmetrics.stringWidth(candidate, FONT, size) > width and line:
            text(pdf, x, y, line, size, color)
            y -= leading
            line = char
        else:
            line = candidate
    if line:
        text(pdf, x, y, line, size, color)
        y -= leading
    return y


def page(pdf, number, section):
    pdf.setFillColor(LIGHT)
    pdf.rect(0, PAGE_H - 57, PAGE_W, 57, fill=1, stroke=0)
    text(pdf, 37, PAGE_H - 36, "HTRBench  |  V2.0 工程补充说明", 16)
    text(pdf, PAGE_W - 180, PAGE_H - 35, section, 10, BLUE)
    pdf.setStrokeColor(colors.HexColor("#cbd8e0"))
    pdf.line(36, 31, PAGE_W - 36, 31)
    text(pdf, 38, 17, "MATLAB R2026a  ·  以 DESIGN_SPEC.md 第 8 节为准", 8, GRAY)
    text(pdf, PAGE_W - 52, 17, str(number), 9, GRAY)


def heading(pdf, y, title):
    text(pdf, 39, y, title, 16, BLUE)
    return y - 31


def bullet(pdf, y, value, size=10.5):
    text(pdf, 42, y, "●", 8, BLUE)
    return wrapped(pdf, value, 62, y, PAGE_W - 110, size, 17) - 8


def formula(pdf, y, value, note):
    pdf.setFillColor(LIGHT)
    pdf.roundRect(42, y - 49, PAGE_W - 84, 66, 6, fill=1, stroke=0)
    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica", 11.5)
    pdf.drawString(57, y - 5, value)
    text(pdf, 57, y - 27, note, 9.5, GRAY)
    return y - 72


def screenshot_page(pdf, number, title, filename, lines):
    page(pdf, number, "四页 UI / 实际截图")
    y = heading(pdf, PAGE_H - 85, title)
    image = ImageReader(str(CAPTURES / filename))
    iw, ih = image.getSize()
    max_w, max_h = PAGE_W - 80, 402
    scale = min(max_w / iw, max_h / ih)
    draw_w, draw_h = iw * scale, ih * scale
    x = (PAGE_W - draw_w) / 2
    top = y + 9
    pdf.drawImage(image, x, top - draw_h, draw_w, draw_h)
    y = top - draw_h - 17
    for line in lines:
        y = bullet(pdf, y, line, 9.5)
    pdf.showPage()


def build():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(OUTPUT), pagesize=(PAGE_W, PAGE_H), pageCompression=1)
    pdf.setTitle("HTRBench V2.0 工程补充说明")
    pdf.setAuthor("HTRBench project")

    page(pdf, 1, "范围与验收")
    y = heading(pdf, PAGE_H - 93, "从界面操作到可审计计算")
    y = wrapped(pdf, "本文补充原有 17 页《界面与算法说明》，以实际运行的 V2.0 界面截图记录四页状态，给出解析 ROI、守恒扩散、实测铜板吸热与批处理的计算步骤。屏幕示例为合成演示工程，没有实物测量真值。", 42, y, PAGE_W - 84, 12, 21) - 20
    y = bullet(pdf, y, "验证环境：MATLAB R2026a；四页图像来自程序窗口；算法测试以 tests/run_all_tests.m 为准。")
    y = bullet(pdf, y, "数据链：照片 → 载体掩膜与标定 → 发热线二值掩膜与有序图链 → 电阻功率 → ROI 裁剪 → 载体内扩散代理场 → 实测铜板反演。")
    y = bullet(pdf, y, "三种输出严格区分：P_ROI 是局部自产电热，P_diffused 是扩散代理场积分，Q_Cu 是由铜板温升反演的吸热率。")
    y = bullet(pdf, y, "V2.0 引入拖动期间复用全场数据、图链过期检查、CSV 列和单位映射、无头多 ROI 批处理，以及单文件 HTML 报告。")
    y = heading(pdf, y - 5, "阅读顺序")
    y = wrapped(pdf, "第 2–5 页：各页面的当前界面、输入和动作。第 6–7 页：公式、边界条件和实现步骤。第 8 页：导入、报告、验证与精度边界。原有 17 页手册保留 V1 的完整图链、电气和标定推导；当计算实现不同时，依 DESIGN_SPEC.md 第 8 节及本补充说明。", 42, y, PAGE_W - 84, 11, 19)
    pdf.showPage()

    screenshot_page(pdf, 2, "1  校正：物理参照与异形载体", "v2_calibration.png", [
        "先读入照片并检查绿色载体轮廓；复杂背景可手绘多边形。两条已知距离用于统一尺度，方向无需垂直。",
        "透视校正需平面上宽、高均已知的矩形四角；四点可重新指定，参考线误差超过 5% 时提示复核。",
    ])
    screenshot_page(pdf, 3, "2  配線抽出：中心线与拓扑修正", "v2_extraction.png", [
        "Frangi 或自带模型路径的 ONNX 得到初始掩膜；画笔、右键擦除、撤销/重做后重建有序图链。",
        "青色是加热线中心线，灰色是冷端；比例尺和拓扑健康度辅助检查。掩膜编辑使旧图链立即过期。",
    ])
    screenshot_page(pdf, 4, "3  解析：单件 ROI 与三种功率", "v2_analysis.png", [
        "输入 ROI 形状、位置、尺寸和电气参数；拖动时更新快速指标，松手后更新完整数值与曲线。",
        "三块数值卡分别是 P_ROI、P_diffused 与 Q_Cu。缺少实测铜板数据时，Q_Cu 显示需输入数据。",
    ])
    screenshot_page(pdf, 5, "4  比較：物理基准、归一化与交付", "v2_compare.png", [
        "在统一物理原点上叠加所选 HTR；可按额定、匹配瞬时总功率或匹配总能量比较。",
        "表格优先显示 P_ROI 与基准相对差异；界面舍入仅影响显示，CSV 保留原数值。报告另含 PNG 和独立 HTML。",
    ])

    page(pdf, 6, "解析几何与电阻")
    y = heading(pdf, PAGE_H - 86, "5.1  局部自发热的精确分配")
    y = bullet(pdf, y, "将每条有序图链边拆为从 p0 到 p1 的线段，用 0 到 1 的参数 t 表示其位置。矩形先变换到局部轴并裁剪四个半平面；圆形求二次方程交点；凹多边形先绕中心旋转，再求所有边交点并以区间中点判断内外。切线和零长度段贡献为零。")
    y = formula(pdf, y, "L_ROI,i = sum_k [(t2,k - t1,k) * norm(p1 - p0)]", "每个线段与 ROI 的交区间长度相加；四象限还要按局部 X/Y 轴细分。")
    y = bullet(pdf, y, "按真实电路拓扑求边电阻 R_i(T)、支路电流 I_b=V/R_b，再由 I²R 得到边功率。ROI 只取边上落入区域的电阻比例；并联支路与非均匀温度不能用全垫长度比替代。")
    y = formula(pdf, y, "P_ROI = sum_i [P_i * L_ROI,i / L_i];    P_i = D * I_b^2 * R_i", "D 为 PWM 占空比；冷端边不产生局部电热。")
    y = bullet(pdf, y, "交互优化只缓存与 ROI 无关的电气状态、载体网格与扩散场；ROI 变化只重新裁剪图链和网格。缓存驻留内存，不进入工程文件。")
    pdf.showPage()

    page(pdf, 7, "扩散与铜板反演")
    y = heading(pdf, PAGE_H - 86, "5.2  载体内守恒扩散代理场")
    y = bullet(pdf, y, "设 M_j 是载体网格掩膜，Q_i 是线源网格功率，G_ji 是非负高斯核。对每个源点先求掩膜内可达权重 Z_i，再将该源点热量分配到目标格。此定义在离散求和中守恒。")
    y = formula(pdf, y, "Z_i = sum_j (M_j*G_ji);    Q_surface,j = eta*M_j*sum_i (G_ji*Q_i/Z_i)", "因此全场代理功率等于 eta 乘以总线源功率；P_diffused 为 ROI 内目标格求和。")
    y = bullet(pdf, y, "仅按目标点除以 G*M 的模糊图不一般守恒，不能作为能量守恒证明。高斯场是受热分布代理，不是求解温度 PDE 或实测热流。")
    y = heading(pdf, y - 2, "5.3  铜板吸热率的独立反演")
    y = formula(pdf, y, "Q_Cu(t) = m_Cu*cp_Cu*dT_Cu/dt + (T_Cu - T_amb)/R_loss", "要求铜板质量、比热、散热热阻及 T_Cu(t) 实测；未知时输出缺失。")
    y = bullet(pdf, y, "时间等间隔时可用 Savitzky–Golay 平滑；不等间隔时按真实时间坐标做局部二次拟合，再对平滑曲线求导。")
    pdf.showPage()

    page(pdf, 8, "数据与限制")
    y = heading(pdf, PAGE_H - 86, "6  可复现导入与报告")
    y = bullet(pdf, y, "Logger CSV 先展示五行和原列名；操作者确认时间、电压、电流、线温、铜板温度、环境温度及各列单位。接受 UTF-8 和 Shift_JIS，换算 s/ms、V/mV、A/mA、°C/K 后验证时间递增和有限数值。")
    y = bullet(pdf, y, "无头批处理调用 htrbench.runBatch(工程路径, ROI 数组, 输出目录)。每个 ROI 保存 CSV、PNG 与独立 HTML；总表 HTR_batch_summary.csv 记录所有组合。HTML 内嵌 SVG，可在浏览器打印成 PDF。")
    y = heading(pdf, y - 4, "7  精度与现场边界")
    y = bullet(pdf, y, "平面照片允许四点单应性校正，但任意方向的两条已知长度不足以唯一确定一般透视变换。相机镜头畸变需要镜头内参或标定照片；无实物靶和现场数据不能保证固定毫米精度。")
    y = bullet(pdf, y, "自动载体轮廓依赖背景对比，可手工修正；ONNX 接口要求用户提供模型和相应工具箱。本项目未随附经过现场验证的学习模型。")
    y = bullet(pdf, y, "验收依据：MATLAB 完整测试、Code Analyzer、四页截图及 HTML/PDF 渲染检查。任何实际性能提升与识别误差，应在指定设备、照片和计时方法下另行测量。")
    pdf.showPage()
    pdf.save()
    print(OUTPUT)


if __name__ == "__main__":
    build()
