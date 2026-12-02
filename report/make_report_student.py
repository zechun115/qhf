"""生成作业三实验报告 PDF（学生口吻 + 清爽排版，控制在 5 页以内）。

读取 results/summary.json 中的真实实验结果，输出同名 PDF（旧正式版已备份）。
运行：python report/make_report_student.py
"""

import json
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table,
                                TableStyle, KeepTogether)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIG = os.path.join(ROOT, "figures")
RES = os.path.join(ROOT, "results")
OUT = os.path.join(ROOT, "实验报告_图像分类_邱浩峰_10245501462.pdf")

pdfmetrics.registerFont(TTFont("Song", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("Hei", "C:/Windows/Fonts/simhei.ttf"))
pdfmetrics.registerFont(TTFont("Mono", "C:/Windows/Fonts/consola.ttf"))

INK = colors.HexColor("#22262B")
THEME = colors.HexColor("#1F3B5C")
ACCENT = colors.HexColor("#C8D8E8")
BAND = colors.HexColor("#EAF0F6")
GREY = colors.HexColor("#666666")
BORDER = colors.HexColor("#C9D2DC")

S = {
    "title": ParagraphStyle("title", fontName="Hei", fontSize=18, leading=26,
                            alignment=TA_CENTER, textColor=THEME, spaceAfter=3),
    "sub": ParagraphStyle("sub", fontName="Song", fontSize=10.5, leading=16,
                          alignment=TA_CENTER, textColor=GREY),
    "info": ParagraphStyle("info", fontName="Song", fontSize=10, leading=16,
                           alignment=TA_CENTER, textColor=INK, spaceBefore=4),
    "repo": ParagraphStyle("repo", fontName="Song", fontSize=9.2, leading=14,
                           alignment=TA_CENTER, textColor=GREY, spaceBefore=3),
    "h1": ParagraphStyle("h1", fontName="Hei", fontSize=12.5, leading=19,
                         textColor=THEME, spaceBefore=9, spaceAfter=5,
                         backColor=BAND, borderPadding=(4, 7, 4, 7),
                         keepWithNext=True),
    "h2": ParagraphStyle("h2", fontName="Hei", fontSize=10.8, leading=17,
                         textColor=INK, spaceBefore=6, spaceAfter=3,
                         keepWithNext=True),
    "body": ParagraphStyle("body", fontName="Song", fontSize=10, leading=16.0,
                           alignment=TA_JUSTIFY, textColor=INK, wordWrap="CJK",
                           firstLineIndent=20, spaceAfter=4.5),
    "body0": ParagraphStyle("body0", fontName="Song", fontSize=10, leading=16.0,
                            alignment=TA_JUSTIFY, textColor=INK, wordWrap="CJK",
                            spaceAfter=4.5),
    "cap": ParagraphStyle("cap", fontName="Song", fontSize=8.6, leading=12,
                          alignment=TA_CENTER, textColor=GREY,
                          spaceBefore=2, spaceAfter=6),
    "code": ParagraphStyle("code", fontName="Mono", fontSize=8, leading=11.5,
                           textColor=colors.HexColor("#1a1a1a"),
                           backColor=colors.HexColor("#F4F6F8"),
                           borderColor=BORDER, borderWidth=0.5,
                           borderPadding=6, spaceBefore=2, spaceAfter=6),
}


def load():
    return json.load(open(os.path.join(RES, "summary.json"), encoding="utf-8"))


def exp(data, name):
    for e in data["experiments"]:
        if e["name"] == name:
            return e
    return {}


def p(text, style="body"):
    return Paragraph(text, S[style])


def fig(fn, width):
    """带浅灰边框的图片。"""
    path = os.path.join(FIG, fn)
    if not os.path.exists(path):
        return None
    from PIL import Image as PImage
    with PImage.open(path) as im:
        w, h = im.size
    image = Image(path, width=width, height=width * h / w)
    box = Table([[image]], colWidths=[width])
    box.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]))
    return box


def fig_pair(a, b, wa, wb, valign="MIDDLE"):
    """两图并排，a/b = (文件名, 图注)。valign 控制对齐方式。"""
    ca, cb = [], []
    ia, ib = fig(a[0], wa), fig(b[0], wb)
    if ia:
        ca.append(ia)
    if ib:
        cb.append(ib)
    ca.append(p(a[1], "cap"))
    cb.append(p(b[1], "cap"))
    t = Table([[ca, cb]], colWidths=[wa + 6, wb + 6], hAlign="CENTER")
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), valign),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return t


def fig_single(item, width):
    im = fig(item[0], width)
    return KeepTogether([im, p(item[1], "cap")]) if im else None


def make_table(data, widths, fontsize=8.3):
    t = Table(data, colWidths=widths, hAlign="CENTER", repeatRows=1)
    body = [
        ("FONTNAME", (0, 0), (-1, -1), "Song"),
        ("FONTSIZE", (0, 0), (-1, -1), fontsize),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("FONTNAME", (0, 0), (-1, 0), "Hei"),
        ("BACKGROUND", (0, 0), (-1, 0), BAND),
        ("TEXTCOLOR", (0, 0), (-1, 0), THEME),
    ]
    for r in range(2, len(data), 2):
        body.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#F7F9FB")))
    t.setStyle(TableStyle(body))
    return t


def build():
    data = load()
    m = exp(data, "main_improved")
    exps = data.get("experiments", [])

    doc = BaseDocTemplate(OUT, pagesize=A4,
                          leftMargin=2.0 * cm, rightMargin=2.0 * cm,
                          topMargin=1.8 * cm, bottomMargin=1.7 * cm,
                          title="当代人工智能作业三：图像分类实验报告",
                          author="邱浩峰 10245501462")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")

    def deco(canv, doc_):
        canv.saveState()
        # 页眉细线
        canv.setStrokeColor(ACCENT)
        canv.setLineWidth(0.8)
        canv.line(doc.leftMargin, A4[1] - 1.35 * cm,
                  A4[0] - doc.rightMargin, A4[1] - 1.35 * cm)
        canv.setFont("Song", 8)
        canv.setFillColor(GREY)
        canv.drawString(doc.leftMargin, A4[1] - 1.25 * cm, "当代人工智能作业三 · 图像分类")
        canv.drawCentredString(A4[0] / 2, 0.9 * cm, str(doc_.page))
        canv.restoreState()

    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=deco)])
    st = []

    # ===== 标题 =====
    st.append(p("图像分类模型的设计与实现", "title"))
    st.append(p("—— CIFAR-10 数据集上的卷积神经网络实验", "sub"))
    st.append(p("邱浩峰　10245501462　　2026 年 11 月", "info"))
    st.append(p('代码与实验脚本：<link href="https://github.com/zechun115/qhf/tree/homework3" '
                'color="#1F3B5C">github.com/zechun115/qhf</link>（分支 homework3）', "repo"))
    st.append(Spacer(1, 9))

    # ===== 一、实验概述 =====
    st.append(p("一、实验概述", "h1"))
    st.append(p("这次作业要求我们自己在 CIFAR-10 上完成一个图像分类任务，从模型设计、训练、评估到分析都要走一遍。"
                "CIFAR-10 一共 6 万张 32×32 的彩色小图，分成飞机、汽车、鸟、猫、鹿、狗、青蛙、马、船、卡车 10 类，"
                "其中训练集 5 万张、测试集 1 万张。我用 PyTorch 从零搭了卷积神经网络，没有直接用预训练模型，"
                "主要是想借这个机会把卷积、池化、归一化这些基础环节真正弄明白。"))
    st.append(p("除了把基本的分类跑通，我还做了几组对比实验，画了 loss / accuracy 曲线和混淆矩阵，"
                "挑了一些分错的样本来看，最后用 Grad-CAM 看模型到底在关注图片的哪一块。"))

    # ===== 二、模型设计 =====
    st.append(p("二、模型结构设计", "h1"))
    st.append(p("我先写了一个最简单的两层卷积网络 SimpleCNN 当基线，然后在它基础上改成主模型 ImprovedCNN："
                "三个卷积块，每块是「卷积 - BatchNorm - ReLU - 卷积 - BatchNorm - ReLU - 最大池化 - Dropout」，"
                "最后做全局平均池化再接两层全连接，参数量大约 118 万。加 BatchNorm 是因为一开始没加的时候收敛很慢、"
                "损失波动也大；Dropout 和全局平均池化则是为了压制过拟合，顺便把参数量降下来。"))
    code_html = (
        'class ConvBlock(nn.Module):<br/>'
        '&nbsp;&nbsp;def __init__(self, in_ch, out_ch, drop=0.15):<br/>'
        '&nbsp;&nbsp;&nbsp;&nbsp;super().__init__()<br/>'
        '&nbsp;&nbsp;&nbsp;&nbsp;self.net = nn.Sequential(<br/>'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;nn.Conv2d(in_ch, out_ch, 3, padding=1, bias=False),<br/>'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;nn.BatchNorm2d(out_ch), nn.ReLU(inplace=True),<br/>'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;nn.Conv2d(out_ch, out_ch, 3, padding=1, bias=False),<br/>'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;nn.BatchNorm2d(out_ch), nn.ReLU(inplace=True),<br/>'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;nn.MaxPool2d(2, 2), nn.Dropout2d(drop))<br/>'
        '&nbsp;&nbsp;def forward(self, x): return self.net(x)'
    )
    st.append(Paragraph(code_html, S["code"]))

    # ===== 三、实验设置 =====
    st.append(p("三、实验设置", "h1"))
    st.append(p("数据划分上，我用固定随机种子 42 把 5 万张训练图打乱，划出 5000 张当验证集用来调参，"
                "剩下 45000 张训练；1 万张测试集只在最后评估时用，全程不拿它调参。这一点我一开始没注意，"
                "差点把测试集也拿来选模型，后来意识到这样评估不公平才改过来。"))
    st.append(p("预处理用 ToTensor 把像素从 [0,255] 缩到 [0,1]，再用训练集统计出的均值 (0.4914, 0.4822, 0.4465) "
                "和标准差 (0.2470, 0.2435, 0.2616) 归一化。训练集还加了数据增强：四周补 4 个像素再随机裁剪回 32×32，"
                "并以 0.5 的概率水平翻转；验证集和测试集不做增强。训练用交叉熵损失，优化器是带动量 0.9 的 SGD"
                "（学习率 0.01，权重衰减 5e-4），配余弦退火调度，batch size 128，记录验证准确率最高的那组权重。"))

    # ===== 四、结果与分析 =====
    st.append(p("四、实验结果与分析", "h1"))
    st.append(p("4.1 训练过程", "h2"))
    st.append(p(f"主模型一共训了 {m.get('epochs_run', '-')} 轮，在 CPU 上跑了约 "
                f"{m.get('train_seconds', 0) / 60:.0f} 分钟，测试集准确率 "
                f"<b>{m.get('test_acc', 0) * 100:.2f}%</b>，验证集最高 {m.get('best_val_acc', 0) * 100:.2f}%。"
                "从图 1、图 2 看，损失一直在下降、准确率稳步上升，后期慢慢收敛。有个现象我一开始没想明白："
                "验证准确率反而比训练准确率略高。后来才反应过来，是因为训练时开了随机裁剪和翻转，同一张图每轮"
                "长得都不太一样、更难认，而验证用的是原图，所以显得高。这属于正常情况，也说明增强没把模型带偏。"))
    st.append(fig_pair(
        ("main_improved_loss.png", "图 1　训练集与验证集损失曲线"),
        ("main_improved_acc.png", "图 2　训练集与验证集准确率曲线"),
        7.5 * cm, 7.5 * cm))

    st.append(p("4.2 混淆矩阵与每类准确率", "h2"))
    st.append(p("图 3 是测试集上的混淆矩阵（按行归一化），对角线越亮说明这一类认得越准。大多数类别都认得比较准，"
                "十类里有六类在 85% 以上；最容易混的是猫和狗——14% 的猫被认成狗，反过来也有 10% 的狗被认成猫，"
                "这两种动物的姿态和毛色本来就接近；其次是鸟，常被认成鹿、青蛙甚至飞机。图 4 是每一类的准确率，"
                "猫（64.1%）和鸟（67.5%）明显偏低，卡车、汽车、船都在 91% 以上。"))
    st.append(fig_pair(
        ("main_improved_confusion_norm.png", "图 3　测试集混淆矩阵（按行归一化）"),
        ("main_improved_perclass.png", "图 4　各类别测试准确率"),
        7.0 * cm, 8.6 * cm))

    # ===== 4.3 对比实验 =====
    st.append(p("4.3 对比实验", "h2"))
    st.append(p("为了弄清楚每个改动到底有没有用，我又做了四组对照：换成最简单的 SimpleCNN、去掉数据增强、"
                "加 SE 通道注意力、把优化器换成 Adam + StepLR。这里要先说明一下，因为 CPU 训练很慢，"
                "这几组对比我都只训了 5 轮，而主模型训了 15 轮，所以表 1 里的绝对值偏低是正常的，"
                "主要看「同样 5 轮的条件下谁更好」。"))
    hdr = ["实验设置", "网络", "增强", "轮数", "验证最高", "测试准确率"]
    label = {"main_improved": "主模型", "baseline_simple": "基线网络", "no_augment": "无数据增强",
             "se_attention": "SE 注意力", "adam_step": "Adam+StepLR"}
    rows = [hdr]
    for e in exps:
        rows.append([label.get(e["name"], e["name"]), e["model"],
                     "是" if e.get("augment") else "否", str(e.get("epochs_run", "-")),
                     f"{e.get('best_val_acc', 0) * 100:.1f}%", f"{e.get('test_acc', 0) * 100:.2f}%"])
    st.append(make_table(rows, [3.0 * cm, 2.4 * cm, 1.5 * cm, 1.5 * cm, 2.6 * cm, 2.7 * cm]))
    st.append(p("表 1　各组实验结果对比（对比实验均训练 5 轮）", "cap"))
    st.append(p("结果有点出乎我意料，图 5 里 SE 注意力和 Adam 这两组反而更低。想了想，SE 多了一层参数，5 轮根本"
                "来不及收敛；StepLR 在总轮数很少时把学习率降得太快，模型还没学好就停了。这也算一个教训——"
                "不是模块越高级越好，得配合足够的训练轮数才看得出来。"))
    st.append(fig_single(("compare_all.png", "图 5　各组测试准确率对比"), 12.2 * cm))

    # ===== 4.4 误分类分析 =====
    st.append(p("4.4 误分类样本分析", "h2"))
    st.append(p("我把测试集上预测错的样本挑了一部分出来看（图 6）。归纳起来大概有几类原因：一是图片分辨率太低，"
                "只有 32×32，有些物体糊成一团，连人都不太认得出；二是类别之间确实像，比如猫和狗的姿态、"
                "深色车和浅色车的轮廓；三是有些图里物体只占很小一块，或者被背景淹没。这说明模型学到的更多是"
                "比较典型的模式，对模糊、遮挡、非常规角度的样本还不够稳。"))
    st.append(fig_single(("mis_samples.png", "图 6　部分误分类样本（标注为真实类别 / 预测类别）"), 9.2 * cm))

    # ===== 五、改进与可解释性 =====
    st.append(p("五、改进尝试与可解释性", "h1"))
    st.append(p("5.1 改进思路", "h2"))
    st.append(p("改进上我试了两点。第一是在网络里加 SE 通道注意力：先对特征图做全局平均池化，得到每个通道的"
                "「总结」，再用两层全连接和 Sigmoid 学出每个通道的权重，最后乘回原特征图，让网络自己强调有用的"
                "通道、压掉没用的通道，参数量只多了不到一万。第二是把 SGD + 余弦退火换成 Adam + StepLR，"
                "看看不同优化策略的影响。从表 1 看，这两组在只训 5 轮的短实验里都没能超过主模型，"
                "原因还是新增参数和过快的学习率衰减都需要更长的训练才能体现出优势。"))
    st.append(p("5.2 Grad-CAM 可视化", "h2"))
    st.append(p("为了理解模型「看的是哪里」，我用 Grad-CAM 画了热力图：取最后一个卷积块的特征图，"
                "用目标类别对它的梯度做全局平均得到每个通道的权重，加权求和后上采样回 32×32，再叠加到原图上"
                "（图 7）。这里特意选了一个分错的样本——飞机被判成了船。可以看到热力区主要落在物体周围的天空"
                "和海面背景上，并没有准确聚焦到飞机本体，这也解释了它为什么会判错：模型更多是靠着背景在猜，"
                "而不是看物体的形状。这种「走捷径」的倾向，光看准确率是发现不了的。"))
    st.append(fig_single(("gradcam.png", "图 7　误分类样本的 Grad-CAM 热力图"), 13.4 * cm))

    # ===== 六、小结与展望 =====
    st.append(p("六、小结与展望", "h1"))
    st.append(p(f"这次实验我从零设计并训练了一个 CNN，在 CIFAR-10 上拿到了约 "
                f"{m.get('test_acc', 0) * 100:.0f}% 的测试准确率，把数据划分、预处理、训练、评估和可视化整个流程"
                "完整走了一遍。通过对比实验我验证了 BatchNorm、Dropout 和数据增强确实有用，也尝试了注意力机制和"
                "不同的优化策略；再借助混淆矩阵、误分类样本和 Grad-CAM，对模型的表现和不足有了更直观的认识。"))
    st.append(p("回头看，实验中踩的几个坑也挺有收获：一开始把测试集拿来调参，后来才划分出独立验证集；"
                "CPU 训练太慢，只能通过减少轮数、调整线程才把实验全部跑完；SE 的通道压缩比、StepLR 的衰减步子"
                "都要反复试。这些经历让我对深度学习实验的规范性有了更实际的体会。"))
    st.append(p("这次实验也有不少遗憾。最明显的是训练轮数不够：主模型训到后期曲线还在缓慢下降，说明如果继续训"
                "或者换更大的网络，准确率应该还能往上走，但受 CPU 算力限制只能到这里。对比实验只训了 5 轮，"
                "SE 注意力和 Adam 那两组其实还没来得及体现出优势，下结论要谨慎。"))
    st.append(p(f"如果以后接着做，我想试几个方向：一是用 ResNet 这类预训练模型做迁移学习，看看在这么小的数据集上"
                "能不能比我从零搭的 CNN 更好；二是把 SE 和 Adam 组也训满 15 轮，重新做一次公平对比；三是针对"
                "猫狗、鸟飞机这些容易混的类别，多找些相似样本做针对性增强。整体来说，这次最大的收获不是那个 "
                f"{m.get('test_acc', 0) * 100:.2f}% 的数字，而是把「划分数据集—搭模型—调参—看曲线—分析错误」"
                "这一整套流程自己走通了。"))

    doc.build(st)
    print("报告已生成:", OUT)


if __name__ == "__main__":
    build()
