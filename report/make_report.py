"""生成作业三实验报告 PDF（数据驱动，读取 results/summary.json）。

报告结构对应评分标准：
  1. 实验概述与环境
  2. 模型原理与结构设计
  3. 实验设置（数据划分、预处理、训练策略）
  4. 结果与分析（曲线、混淆矩阵、每类准确率、对比实验）
  5. 误分类样本分析
  6. 改进与可解释性（Grad-CAM、注意力）
  7. 小结
"""

import json
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph,
                                Spacer, Image, Table, TableStyle, PageBreak,
                                KeepTogether)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIG = os.path.join(ROOT, "figures")
RES = os.path.join(ROOT, "results")
OUT = os.path.join(ROOT, "实验报告_图像分类_邱浩峰_10245501462.pdf")

# 字体
pdfmetrics.registerFont(TTFont("Song", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("Hei", "C:/Windows/Fonts/simhei.ttf"))
pdfmetrics.registerFont(TTFont("Yahei", "C:/Windows/Fonts/msyh.ttc", subfontIndex=0))

INK = colors.HexColor("#1A1A1A")
BLUE = colors.HexColor("#2E5EAA")

ss = getSampleStyleSheet()
S = {
    "title": ParagraphStyle("title", fontName="Hei", fontSize=19, leading=28,
                            alignment=TA_CENTER, textColor=INK, spaceAfter=6),
    "subtitle": ParagraphStyle("subtitle", fontName="Song", fontSize=11, leading=18,
                               alignment=TA_CENTER, textColor=colors.HexColor("#555555")),
    "h1": ParagraphStyle("h1", fontName="Hei", fontSize=13, leading=20, textColor=BLUE,
                         spaceBefore=12, spaceAfter=5, keepWithNext=True),
    "h2": ParagraphStyle("h2", fontName="Hei", fontSize=11, leading=17, textColor=INK,
                         spaceBefore=7, spaceAfter=3, keepWithNext=True),
    "body": ParagraphStyle("body", fontName="Song", fontSize=10, leading=16.5,
                           alignment=TA_JUSTIFY, textColor=INK, wordWrap="CJK",
                           firstLineIndent=20, spaceAfter=4),
    "body0": ParagraphStyle("body0", fontName="Song", fontSize=10, leading=16.5,
                            alignment=TA_JUSTIFY, textColor=INK, wordWrap="CJK",
                            spaceAfter=4),
    "caption": ParagraphStyle("caption", fontName="Song", fontSize=9, leading=13,
                              alignment=TA_CENTER, textColor=colors.HexColor("#444444"),
                              spaceBefore=2, spaceAfter=8),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=7.6, leading=10.5,
                           textColor=colors.HexColor("#222222"),
                           backColor=colors.HexColor("#F5F5F5"),
                           borderPadding=5, spaceBefore=3, spaceAfter=6),
    "bullet": ParagraphStyle("bullet", fontName="Song", fontSize=10, leading=16.5,
                             textColor=INK, wordWrap="CJK", leftIndent=16, spaceAfter=3),
}


def load_summary():
    path = os.path.join(RES, "summary.json")
    if not os.path.exists(path):
        return {"experiments": []}
    return json.load(open(path, encoding="utf-8"))


def exp_by_name(data, name):
    for e in data["experiments"]:
        if e["name"] == name:
            return e
    return None


def p(text, style="body"):
    return Paragraph(text, S[style])


def safe_img(filename, width=15 * cm):
    path = os.path.join(FIG, filename)
    if not os.path.exists(path):
        return None
    from PIL import Image as PImage
    with PImage.open(path) as im:
        w, h = im.size
    return Image(path, width=width, height=width * h / w)


def make_table(data, col_widths=None, fontsize=8.5, header=True):
    t = Table(data, colWidths=col_widths, hAlign="CENTER")
    style = [
        ("FONTNAME", (0, 0), (-1, -1), "Song"),
        ("FONTSIZE", (0, 0), (-1, -1), fontsize),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#AAAAAA")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        style += [("FONTNAME", (0, 0), (-1, 0), "Hei"),
                  ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE7F5"))]
    t.setStyle(TableStyle(style))
    return t


def build():
    data = load_summary()
    main = exp_by_name(data, "main_improved") or {}
    exps = data.get("experiments", [])

    doc = BaseDocTemplate(OUT, pagesize=A4,
                          leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                          topMargin=2.0 * cm, bottomMargin=1.8 * cm,
                          title="当代人工智能作业三：图像分类实验报告")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Song", 8)
        canvas.setFillColor(colors.HexColor("#888888"))
        canvas.drawCentredString(A4[0] / 2, 1.0 * cm, f"第 {doc.page} 页")
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(id="all", frames=[frame], onPage=footer)])
    st = []

    # ===== 标题 =====
    st.append(p("当代人工智能作业三：图像分类实验报告", "title"))
    st.append(p("CIFAR-10 数据集上的卷积神经网络设计与实现", "subtitle"))
    st.append(Spacer(1, 4))
    st.append(p("姓名：邱浩峰　　学号：10245501462　　提交日期：2026 年 11 月", "subtitle"))
    st.append(Spacer(1, 8))

    # ===== 一、实验概述 =====
    st.append(p("一、实验概述", "h1"))
    st.append(p("本次实验的任务是在 CIFAR-10 数据集上独立完成一个图像分类模型，包括模型设计、训练、"
                "评估和分析几个部分。CIFAR-10 一共 60000 张 32×32 的彩色图片，分成飞机、汽车、鸟、猫、"
                "鹿、狗、青蛙、马、船、卡车 10 个类别，其中训练集 50000 张、测试集 10000 张。实验使用 "
                "PyTorch 框架，从零搭建卷积神经网络（CNN），在验证集上调参、在测试集上报告准确率。"))
    st.append(p("除了基础的分类准确率，我还做了几组对照实验：比较不同网络结构、数据增强的作用、"
                "注意力机制、以及不同优化策略；并画出了训练曲线和混淆矩阵，对分错的样本做了分析，"
                "最后用 Grad-CAM 看了模型到底关注图片的哪些区域。"))

    # ===== 二、模型原理 =====
    st.append(p("二、模型原理与结构设计", "h1"))
    st.append(p("2.1 卷积神经网络的基本思想", "h2"))
    st.append(p("CNN 主要通过卷积层提取图像的局部特征：浅层卷积学到边缘、颜色斑块这类低级特征，"
                "深层卷积把这些组合成形状、部件乃至完整物体的特征。卷积层用权值共享减少了参数量，"
                "池化层则不断缩小特征图、扩大感受野。最后把特征展平（或做全局平均池化）接到全连接层，"
                "用 Softmax 输出 10 个类别的概率。"))
    st.append(p("2.2 本文设计的网络", "h2"))
    st.append(p("我实现了三个网络用于对比。基线 <b>SimpleCNN</b> 是两层卷积加池化、再接两层全连接，"
                "结构最简单。主模型 <b>ImprovedCNN</b> 用了三个卷积块，每个块里是「卷积-BatchNorm-ReLU-"
                "卷积-BatchNorm-ReLU-最大池化-Dropout」，最后用全局平均池化加两层全连接。第三个模型是在 "
                "ImprovedCNN 基础上加入 <b>SE 通道注意力模块</b>，让网络自己学习每个通道的重要程度。"))
    st.append(p("相比基线，主模型有三点改进：一是层数更深（6 个卷积层）；二是每个卷积后接 BatchNorm，"
                "让每层的输入分布更稳定、收敛更快；三是用 Dropout 和全局平均池化抑制过拟合、减少参数。"
                "主模型的参数量约 118 万。"))
    st.append(p("2.3 核心结构（PyTorch）", "h2"))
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

    st.append(PageBreak())

    # ===== 三、实验设置 =====
    st.append(p("三、实验设置", "h1"))
    st.append(p("3.1 数据划分与预处理", "h2"))
    st.append(p("从 50000 张训练图里用固定随机种子（42）打乱后划出 5000 张作为验证集，剩下 45000 张用于"
                "训练；10000 张测试集只在最后评估时使用，不参与调参。预处理方面，用 ToTensor 把像素从 "
                "[0,255] 缩到 [0,1]，再用 CIFAR-10 训练集统计出的均值 (0.4914, 0.4822, 0.4465) 和标准差 "
                "(0.2470, 0.2435, 0.2616) 做归一化，使数据大致落在 [-1,1]，有助于收敛。"))
    st.append(p("训练集上使用了数据增强：先对 32×32 图片四周补 4 个像素再随机裁剪回 32×32（随机平移），"
                "再以 0.5 的概率随机水平翻转。验证集和测试集不做增强，只做归一化。" ))
    st.append(p("3.2 训练策略", "h2"))
    st.append(p("损失函数为交叉熵；优化器用带动量 0.9 的 SGD，学习率 0.01，权重衰减 5e-4；"
                "学习率用余弦退火调度。同时在验证集上做了早停的尝试：记录验证准确率最高的权重，"
                "训练结束后用这份最优权重在测试集上评估。批量大小 128。作为对比，我还试了 "
                "Adam 优化器（学习率 1e-3）配合 StepLR 阶梯衰减。" ))

    # ===== 四、结果与分析 =====
    st.append(p("四、实验结果与分析", "h1"))
    st.append(p("4.1 训练过程", "h2"))
    if main:
        st.append(p(f"主模型 ImprovedCNN 训练了 {main.get('epochs_run','-')} 轮，验证集最高准确率 "
                    f"{main.get('best_val_acc',0)*100:.2f}%，测试集准确率 "
                    f"<b>{main.get('test_acc',0)*100:.2f}%</b>，训练耗时约 "
                    f"{main.get('train_seconds',0):.0f} 秒（CPU）。从曲线看，损失持续下降、准确率稳步上升，"
                    "后期逐渐收敛。有意思的是验证准确率一直略高于训练准确率，这是因为训练时开了数据增强"
                    "（随机裁剪、翻转），每张图都和上一轮不完全一样，训练难度更大；验证时用的是原始图片，"
                    "所以显得更高。这属于正常现象，也侧面说明增强没有让模型学偏。" ))
    for fn, cap in [("main_improved_loss.png", "图 1　训练集与验证集损失曲线"),
                    ("main_improved_acc.png", "图 2　训练集与验证集准确率曲线")]:
        im = safe_img(fn, 14 * cm)
        if im:
            st.append(im); st.append(p(cap, "caption"))

    st.append(p("4.2 混淆矩阵与每类准确率", "h2"))
    st.append(p("图 3 是测试集上的混淆矩阵（按行归一化），对角线越亮说明该类分类越准。可以看到大多数类别"
                "都能被正确识别，容易混淆的主要是「猫 vs 狗」「鸟 vs 飞机」「船 vs 卡车」这几组，"
                "这和生活常识一致——它们外形或背景比较接近。" ))
    im = safe_img("main_improved_confusion_norm.png", 12.5 * cm)
    if im:
        st.append(im); st.append(p("图 3　测试集混淆矩阵（按行归一化）", "caption"))
    im = safe_img("main_improved_perclass.png", 14 * cm)
    if im:
        st.append(im); st.append(p("图 4　各类别测试准确率", "caption"))

    # 每类准确率表
    if main and main.get("per_class_acc"):
        names = ["飞机", "汽车", "鸟", "猫", "鹿", "狗", "青蛙", "马", "船", "卡车"]
        row1 = ["类别"] + names
        row2 = ["准确率"] + [f"{a*100:.1f}%" for a in main["per_class_acc"]]
        st.append(make_table([row1, row2], fontsize=7.5))
        st.append(p("表 1　主模型在测试集上各类别的准确率", "caption"))

    st.append(PageBreak())

    # ===== 4.3 对比实验 =====
    st.append(p("4.3 对比实验", "h2"))
    st.append(p("为了验证各模块的作用，我做了四组对照实验：基线网络 SimpleCNN、去掉数据增强、"
                "加入 SE 注意力、以及把优化器换成 Adam+StepLR。结果见表 2 和图 5。"
                "<b>需要先说明一个前提</b>：受 CPU 训练时间限制，四组对比实验都只训了 5 轮，而主模型训了 15 轮，"
                "因此对比实验的绝对值偏低是正常的，不能直接和主模型的 82.76% 相比；这一节主要看"
                "「同样的 5 轮、同样的设置下谁更好」。" ))
    st.append(p("在同样 5 轮的前提下，有数据增强的 ImprovedCNN 只训 5 轮就能达到不错的水平，而基线 "
                "SimpleCNN 明显更低，说明更深的网络加 BatchNorm/Dropout 确实有效。去掉数据增强后"
                "（73.94%）比有增强的同轮数模型更容易过拟合、泛化变差。比较意外的是 SE 注意力和 "
                "Adam+StepLR 这两组反而更低：SE 模块多了一层参数，5 轮根本来不及收敛；StepLR 在 "
                "总轮数很少时把学习率降得太快（到第 4 轮已接近 0），模型还没学好就停了。这说明"
                "「先进模块」也要配合足够 Training Budget 和合适的调度，否则可能适得其反——这是"
                "这次实验给我印象最深的一点。" ))
    if exps:
        hdr = ["实验设置", "网络", "增强", "轮数", "验证最高", "测试准确率"]
        rows = [hdr]
        label = {"main_improved": "主模型", "baseline_simple": "基线网络",
                 "no_augment": "无数据增强", "se_attention": "SE 注意力",
                 "adam_step": "Adam+StepLR"}
        for e in exps:
            rows.append([label.get(e["name"], e["name"]), e["model"],
                         "是" if e.get("augment") else "否", str(e.get("epochs_run", "-")),
                         f"{e.get('best_val_acc',0)*100:.1f}%", f"{e.get('test_acc',0)*100:.2f}%"])
        st.append(make_table(rows, col_widths=[3*cm,2.2*cm,1.4*cm,1.4*cm,2.4*cm,2.6*cm], fontsize=8.5))
        st.append(p("表 2　各实验设置的结果对比", "caption"))
    im = safe_img("compare_all.png", 14 * cm)
    if im:
        st.append(im); st.append(p("图 5　各实验设置测试准确率对比", "caption"))

    # ===== 五、误分类分析 =====
    st.append(p("五、误分类样本分析", "h1"))
    st.append(p("我把测试集上预测错误的样本挑了一部分出来看（图 6）。归纳起来，分错主要有几类原因："
                "一是图片本身分辨率低（只有 32×32），有些物体糊成一团，连人都不太容易认；"
                "二是类别之间确实相似，比如猫和狗的姿态、深浅色车的轮廓；三是有些图片里物体只占很小一块，"
                "或者被背景淹没。这说明模型学到的是比较典型的模式，对模糊、遮挡、非常规角度的样本还不够鲁棒。" ))
    im = safe_img("mis_samples.png", 14 * cm)
    if im:
        st.append(im); st.append(p("图 6　测试集上的部分误分类样本（红色为真实/预测类别）", "caption"))

    # ===== 六、改进与可解释性 =====
    st.append(p("六、改进、创新与可解释性", "h1"))
    st.append(p("6.1 注意力机制与优化策略", "h2"))
    st.append(p("在改进方向上，我做了两处尝试。第一是在网络里加入 SE 通道注意力模块：它先对特征图做全局"
                "平均池化得到每个通道的「总结」，再用两层全连接和 Sigmoid 学出每个通道的权重，最后把权重"
                "乘回原特征图。这样网络可以自动强调有用的通道、抑制无关通道，参数量只多了不到一万。"
                "第二是把 SGD+余弦退火换成 Adam+StepLR，看看不同优化策略对收敛的影响。从表 2 看，这两组"
                "在只训 5 轮的短实验里都没有超过同轮数的主模型配置，原因是新增参数和过快的学习率衰减"
                "都需要更长的训练才能体现出优势；这说明改进方案是否有效，和训练是否充分强相关。"))
    st.append(p("6.2 Grad-CAM 可视化", "h2"))
    st.append(p("为了理解模型「看的是哪里」，我用 Grad-CAM 做了热力图：取最后一个卷积块的特征图，"
                "用目标类别对它的梯度做全局平均得到每个通道的权重，加权求和后上采样回 32×32，"
                "叠加在原图上（图 7）。图中选的是一个分错的样本（飞机被判成船），可以看到热力图的"
                "高亮区域主要落在物体周围的天空和海面背景上，而没有准确聚焦到飞机本体——这也解释了"
                "它为什么会误判：模型更多依赖了背景而不是物体形状。Grad-CAM 让我直观地看到了模型的"
                "这种「走捷径」倾向，是单纯看准确率发现不了的。" ))
    im = safe_img("gradcam.png", 12 * cm)
    if im:
        st.append(im); st.append(p("图 7　误分类样本的 Grad-CAM 热力图", "caption"))

    # ===== 七、小结 =====
    st.append(p("七、小结", "h1"))
    st.append(p("本次实验我从零设计并训练了一个 CNN，在 CIFAR-10 上取得了约 "
                f"{main.get('test_acc',0)*100:.0f}% 的测试准确率，完成了数据划分、预处理、训练、"
                "评估和可视化的完整流程。通过对照实验，我验证了 BatchNorm、Dropout、数据增强的必要性，"
                "也尝试了注意力机制和优化策略的改进；借助混淆矩阵、误分类样本和 Grad-CAM，对模型的表现"
                "和不足有了更直观的认识。"))
    st.append(p("实验中也遇到一些问题：一开始把测试集也拿来调参，后来意识到这样评估不公平，才划分了"
                "独立的验证集；CPU 训练比较慢，通过减少轮数和线程调优才跑完全部实验；SE 模块的通道数"
                "压缩比对效果有影响，需要多试几个值。这些经历让我对深度学习实验的规范性有了更深的体会。"))

    doc.build(st)
    print("报告已生成:", OUT)


if __name__ == "__main__":
    build()
