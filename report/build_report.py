"""按《实验报告模板》的版式生成 report.pdf。

模板参数（从 实验报告模板.docx 的样式表读出）：
  页面 A4，左 1.2cm / 右 1.0cm / 上 2.5cm / 下 2.12cm
  标题 22pt 黑体居中；一级标题 14pt 黑体加粗；二级标题 12pt 黑体加粗
  正文 12pt 宋体，行距 17.3pt（144%），首行缩进 24pt，两端对齐
  图表题注 12pt 宋体居中
"""
import json
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
FIG = os.path.join(ROOT, "figures")
OUT = os.path.join(ROOT, "report.pdf")

pdfmetrics.registerFont(TTFont("Song", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("Hei", "C:/Windows/Fonts/simhei.ttf"))

BLACK = colors.black
S = {
    "title": ParagraphStyle("title", fontName="Hei", fontSize=22, leading=26,
                            alignment=TA_CENTER, textColor=BLACK, spaceAfter=18),
    "h1": ParagraphStyle("h1", fontName="Hei", fontSize=14, leading=20,
                         spaceBefore=9, spaceAfter=3, textColor=BLACK,
                         keepWithNext=True),
    "h2": ParagraphStyle("h2", fontName="Hei", fontSize=12, leading=17.3,
                         spaceBefore=5, spaceAfter=3, textColor=BLACK,
                         keepWithNext=True),
    "body": ParagraphStyle("body", fontName="Song", fontSize=12, leading=17.3,
                           alignment=TA_JUSTIFY, firstLineIndent=24,
                           wordWrap="CJK", spaceAfter=0),
    "body0": ParagraphStyle("body0", fontName="Song", fontSize=12, leading=17.3,
                            alignment=TA_JUSTIFY, wordWrap="CJK"),
    "cap": ParagraphStyle("cap", fontName="Song", fontSize=12, leading=17.3,
                          alignment=TA_CENTER, spaceBefore=6, spaceAfter=6),
    "link": ParagraphStyle("link", fontName="Song", fontSize=10.5, leading=15,
                           alignment=TA_CENTER, textColor=colors.HexColor("#1F4E9C"),
                           spaceBefore=0, spaceAfter=2),
    "math": ParagraphStyle("math", fontName="Song", fontSize=12, leading=25,
                           leftIndent=24, spaceBefore=2, spaceAfter=2,
                           alignment=TA_LEFT, wordWrap="CJK"),
    "bullet": ParagraphStyle("bullet", fontName="Song", fontSize=12, leading=17.3,
                             leftIndent=30, firstLineIndent=-12,
                             alignment=TA_JUSTIFY, wordWrap="CJK"),
    "cell": ParagraphStyle("cell", fontName="Song", fontSize=9.5, leading=13,
                           alignment=TA_CENTER, wordWrap="CJK"),
    "cellL": ParagraphStyle("cellL", fontName="Song", fontSize=9.5, leading=13,
                            alignment=TA_LEFT, wordWrap="CJK"),
    "cellS": ParagraphStyle("cellS", fontName="Song", fontSize=8.4, leading=10.8,
                            alignment=TA_LEFT, wordWrap="CJK"),
    "cellC": ParagraphStyle("cellC", fontName="Song", fontSize=8.4, leading=10.8,
                            alignment=TA_CENTER, wordWrap="CJK"),
    "ref": ParagraphStyle("ref", fontName="Song", fontSize=10.5, leading=15,
                          alignment=TA_LEFT, leftIndent=0, wordWrap="CJK"),
    "code": ParagraphStyle("code", fontName="Song", fontSize=8.6, leading=11.4,
                           textColor=colors.HexColor("#111111"),
                           backColor=colors.HexColor("#F6F7F9"),
                           borderColor=colors.HexColor("#CBD2DA"), borderWidth=0.5,
                           borderPadding=5, spaceBefore=3, spaceAfter=3),
}


def p(text, style="body"):
    return Paragraph(text, S[style])


def fig(name, width_cm):
    path = os.path.join(FIG, name)
    if not os.path.exists(path):
        return None
    from PIL import Image as PImage
    with PImage.open(path) as im:
        w, h = im.size
    return Image(path, width=width_cm * cm, height=width_cm * cm * h / w)


def figure_block(name, caption, width_cm):
    im = fig(name, width_cm)
    if im is None:
        return []
    return [Spacer(1, 4), KeepTogether([im, p(caption, "cap")])]


def data_table(rows, col_widths_cm, header=True, align=None, font_size=9.5, leading=13):
    """align: 每列的对齐方式列表（"C"/"L"），默认全居中。"""
    t = Table(rows, colWidths=[w * cm for w in col_widths_cm], hAlign="CENTER")
    style = [
        ("FONTNAME", (0, 0), (-1, -1), "Song"),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        ("LEADING", (0, 0), (-1, -1), leading),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#333333")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if align:
        for j, a in enumerate(align):
            if a == "L":
                style.append(("ALIGN", (j, 0), (j, -1), "LEFT"))
    if header:
        style += [("FONTNAME", (0, 0), (-1, 0), "Hei"),
                  ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EFEFEF"))]
    t.setStyle(TableStyle(style))
    return t


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)
