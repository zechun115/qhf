"""生成实验报告 PDF（简洁的学生报告，4 页以内）。

运行：python experiments/make_report_short.py
输出：实验二_实验报告_邱浩峰_10245501462.pdf
"""
from __future__ import annotations

import json
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(HERE, "results")
FIG = os.path.join(HERE, "figures")
OUT = os.path.join(ROOT, "实验二_实验报告_邱浩峰_10245501462.pdf")
REPO = "https://github.com/zechun115/qhf.git"

pdfmetrics.registerFont(TTFont("SUN", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("HEI", "C:/Windows/Fonts/simhei.ttf"))
pdfmetrics.registerFont(TTFont("MONO", "C:/Windows/Fonts/consola.ttf"))

INK = colors.HexColor("#000000")
GREY = colors.HexColor("#595959")
LINE = colors.HexColor("#808080")

S = {
    "title": ParagraphStyle("title", fontName="HEI", fontSize=15, leading=22,
                            alignment=TA_CENTER, textColor=INK, spaceAfter=3),
    "info": ParagraphStyle("info", fontName="SUN", fontSize=10, leading=16,
                           alignment=TA_CENTER, textColor=INK),
    "link": ParagraphStyle("link", fontName="SUN", fontSize=10, leading=16,
                           alignment=TA_CENTER, textColor=INK),
    "body": ParagraphStyle("body", fontName="SUN", fontSize=10, leading=17,
                           alignment=TA_JUSTIFY, textColor=INK, wordWrap="CJK",
                           spaceAfter=3, firstLineIndent=20),
    "body0": ParagraphStyle("body0", fontName="SUN", fontSize=10, leading=17,
                            alignment=TA_JUSTIFY, textColor=INK, wordWrap="CJK",
                            spaceAfter=3),
    "h1": ParagraphStyle("h1", fontName="HEI", fontSize=11.5, leading=17,
                         textColor=INK, spaceBefore=9, spaceAfter=2, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="HEI", fontSize=10, leading=16,
                         textColor=INK, spaceBefore=4, spaceAfter=1, keepWithNext=1),
    "cap": ParagraphStyle("cap", fontName="SUN", fontSize=8.6, leading=12,
                          alignment=TA_CENTER, textColor=INK, spaceBefore=2,
                          spaceAfter=5),
    "code": ParagraphStyle("code", fontName="MONO", fontSize=8.2, leading=11.5,
                           textColor=INK, backColor=colors.HexColor("#F5F5F5"),
                           borderPadding=3, leftIndent=10, rightIndent=10,
                           spaceBefore=2, spaceAfter=4),
    "bullet": ParagraphStyle("bullet", fontName="SUN", fontSize=10, leading=17,
                             textColor=INK, spaceAfter=2, leftIndent=16,
                             bulletIndent=4, wordWrap="CJK"),
}


def load(name):
    with open(os.path.join(RES, name), encoding="utf-8") as f:
        return json.load(f)


class Report:
    def __init__(self, path):
        self.story = []
        self.fig_n = 0
        self.tab_n = 0
        doc = BaseDocTemplate(path, pagesize=A4,
                              leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                              topMargin=1.9 * cm, bottomMargin=1.8 * cm,
                              title="实验二 搜索算法 实验报告",
                              author="邱浩峰 10245501462")
        frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")

        def on_page(canv, doc_):
            canv.saveState()
            canv.setFont("SUN", 9)
            canv.setFillColor(GREY)
            canv.drawCentredString(A4[0] / 2, 1.0 * cm, str(doc_.page))
            canv.restoreState()

        doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=on_page)])
        self.doc = doc

    def h1(self, text):
        self.story.append(Paragraph(text, S["h1"]))

    def h2(self, text):
        self.story.append(Paragraph(text, S["h2"]))

    def p(self, text, style="body"):
        self.story.append(Paragraph(text, S[style]))

    def bullets(self, items):
        for it in items:
            self.story.append(Paragraph(it, S["bullet"], bulletText="·"))

    @staticmethod
    def _cjk(line: str) -> str:
        """Consolas 没有中文字形，中文片段切回宋体。"""
        out, buf, mode = [], [], None
        for ch in line:
            cur = "cjk" if ord(ch) > 127 else "asc"
            if cur != mode and buf:
                seg = "".join(buf)
                out.append(f'<font name="SUN">{seg}</font>' if mode == "cjk" else seg)
                buf = []
            mode = cur
            buf.append(ch)
        if buf:
            seg = "".join(buf)
            out.append(f'<font name="SUN">{seg}</font>' if mode == "cjk" else seg)
        return "".join(out)

    def code(self, text):
        html = "<br/>".join(self._cjk(l.replace(" ", "&nbsp;")) for l in text.split("\n"))
        self.story.append(Paragraph(html, S["code"]))

    def fig(self, name, caption, width):
        self.fig_n += 1
        img = Image(os.path.join(FIG, name))
        ratio = img.imageHeight / img.imageWidth
        img.drawWidth = width * cm
        img.drawHeight = width * cm * ratio
        img.hAlign = "CENTER"
        self.story.append(KeepTogether(
            [img, Paragraph(f"图 {self.fig_n}  {caption}", S["cap"])]))

    def tab(self, header, rows, caption, col_widths=None, font_size=8.8):
        self.tab_n += 1
        t = Table([header] + rows, colWidths=col_widths, repeatRows=1, hAlign="CENTER")
        t.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, 0), "HEI", font_size),
            ("FONT", (0, 1), (-1, -1), "SUN", font_size),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F2F2F2")),
            ("GRID", (0, 0), (-1, -1), 0.4, LINE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, -1), 1.8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ]))
        self.story.append(KeepTogether(
            [t, Paragraph(f"表 {self.tab_n}  {caption}", S["cap"])]))

    def build(self):
        self.doc.build(self.story)


# =========================================================================== #
d1, d2, d3 = load("exp1_maze.json"), load("exp2_tiebreak.json"), load("exp3_weighted.json")
d4, d5, d6 = load("exp4_alphabeta.json"), load("exp5_treasure.json"), load("exp6_extension.json")

r = Report(OUT)

r.story.append(Paragraph("实验二　搜索算法", S["title"]))
r.story.append(Paragraph("姓名：邱浩峰　　学号：10245501462", S["info"]))
r.story.append(Paragraph(
    f'代码地址（homework2 分支）：<font color="#1F4E79"><u>{REPO}</u></font>', S["link"]))
r.story.append(Spacer(1, 0.15 * cm))

# --------------------------------------------------------------------------- #
r.h1("一、做了什么，结果对不对")
r.p("这次实验一共四道题：前两题用 A* 找最短路径，第三题写 Minimax 和 Alpha-Beta 剪枝，"
    "第四题把两者合起来算两个人抢宝藏。我把题面给的例子都跑了一遍，结果和预期一样，"
    "列在表 1 里。main.py 是入口，运行以后会自己把结果和预期比对一遍。")
r.tab(["题目", "要求", "我跑出来的结果", "对不对"],
      [["一　迷宫寻路", "最短路径", "8 个点，代价 6", "对"],
       ["二　加权地形", "最小代价", "7", "对"],
       ["三　博弈树", "根节点得分", "5", "对"],
       ["四　宝藏 H=2", "A 的第一步", "T2，收益差 -1", "对"],
       ["四　宝藏 H=4", "A 的第一步", "T3，收益差 3", "对"]],
      "四道题的运行结果",
      col_widths=[3.2 * cm, 3.4 * cm, 7.0 * cm, 2.4 * cm])

# --------------------------------------------------------------------------- #
r.h1("二、题目一：迷宫寻路")
r.h2("2.1　怎么写")
r.p("我用的是 A*。open 表用 heapq 做小顶堆，按 f = g + h 出队，closed 用集合记已经扩展过的"
    "格子。同一个格子可能进堆好几次，所以取出来的时候先看它有没有扩展过，是就跳过，"
    "这样省得去堆里改元素。上下左右四个方向走，每步代价算 1，h 用曼哈顿距离。")
r.code("起点入堆，g[起点] = 0\n"
       "while 堆不空:\n"
       "    取 f 最小的格子 n；若已扩展过就跳过\n"
       "    若 n 是终点：沿 parent 回溯输出路径\n"
       "    否则更新四个邻居的 g 和 parent，重新入堆")

r.h2("2.2　结果和一点对比")
r.p("题面那个 5×5 迷宫输出 (0,0)→(0,1)→(0,2)→(1,2)→(1,3)→(1,4)→(2,4)→(3,4)，8 个点、"
    "代价 6。我又试了个起点被墙堵死的例子，返回空列表，没报错。图 1 是我把 h=0 和用曼哈顿"
    "两种情况画出来对比的，格子里的数字是第几个被扩展：不给启发的时候是一圈圈往外摊，"
    "用了曼哈顿基本就顺着一条线走过去了。")
r.fig("fig1_maze.png", "同一张迷宫上两种做法的搜索过程", 11.2)

ps, pc = d1["per_size"], d1["pct_expanded"]
r.tab(["地图大小", "h = 0", "曼哈顿", "切比雪夫", "欧氏", "曼哈顿占比", "h=0 占比"],
      [[f"{n}×{n}"] + [f"{ps[n][k]['mean']:,.0f}" for k in
                       ("zero", "manhattan", "chebyshev", "euclidean")]
       + [f"{pc[n]['manhattan']:.0f}%", f"{pc[n]['zero']:.0f}%"]
       for n in ("21", "41", "61", "81")],
      "随机迷宫（28% 是墙，每个大小 20 张）平均扩展了多少格子",
      col_widths=[2.4 * cm, 2.4 * cm, 2.4 * cm, 2.6 * cm, 2.2 * cm, 2.3 * cm, 2.3 * cm])
r.p("有个地方我一开始没想通：在 5×5 的小图上，切比雪夫只要 12 个节点，比曼哈顿的 14 个还少，"
    "我以为代码写错了。后来把地图放大、每张都跑 20 次才明白，图太小的时候，一两个格子的入堆"
    "先后就能把数字改掉，看不出规律。图一大差距就出来了：81×81 上曼哈顿只看了 15% 的能走的"
    "格子，h=0 要看 71%。大概是因为不给启发就得把比最优解便宜的地方全走一遍才敢停。")
r.p(f"顺手还试了两处小改动，记一下：f 一样的时候先取 h 小的，扩展节点是 "
    f"{d2['h']['expanded']:,.0f} 个，按入队先后是 {d2['none']['expanded']:,.0f} 个，先取 h 大的要 "
    f"{d2['g']['expanded']:,.0f} 个，只改了一个排序的键就差出一倍。还有把 f 改成 g + w·h，"
    f"w=1.2 时节点从 {d1['weighted_astar'][0]['expanded']:,.0f} 降到 "
    f"{d1['weighted_astar'][1]['expanded']:,.0f}，路只长了 "
    f"{d1['weighted_astar'][1]['cost_ratio']-1:.1%}；w=3 只要 "
    f"{d1['weighted_astar'][4]['expanded']:,.0f} 个节点，但路长了 "
    f"{d1['weighted_astar'][4]['cost_ratio']-1:.1%}。所以不是一定要最短的话，w 调大挺划算。")

# --------------------------------------------------------------------------- #
r.h1("三、题目二：加权地形")
r.p("最优路径是 (0,0)→(1,0)→(2,0)→(3,0)→(3,1)→(3,2)→(4,2)→(4,3)→(4,4)，绕开中间权值 8 "
    "和 3 的格子走，代价 7。这里我算错过一次：把走进 E 的那一步也按格子上的数加了，得 9，"
    "跟预期对不上。回头看题面才发现最后一步是不算代价的，把 E 记 0 就对了。")
ru = d3["random_unit"]
r.p(f"曼哈顿在这里还是能用的，因为每步最少花 1（E 记 0 只会更便宜），h 不会比真实剩下的代价大。"
    f"不过用起来效果一般：权值 1~9 的 41×41 随机地图上，h=0 平均扩展 {ru['zero']:,.0f} 个格子，"
    f"曼哈顿 {ru['manhattan*1']:,.0f} 个，几乎没差。我理解是走一步实际要花 5 左右，而 h 还按 1 算，"
    f"数太小，排不排序都由 g 说了算。")
sk = d3["sweep_k"]
r.p("既然 h 偏小，我就试着给它乘个系数 k。这批地图最小权值是 3，按书上的说法 k 不超过 3 就还"
    "算没高估。")
r.tab(["k", "平均扩展节点", "代价 / 最优代价", "算出次优解的比例"],
      [[f"{x['k']:g}", f"{x['expanded']:,.0f}", f"{x['cost_ratio']:.4f}",
        f"{x['suboptimal_rate']*100:.0f}%"] for x in sk],
      "给 h 乘 k 以后的变化（41×41，20 张图）")
r.p("结果和书上说的对得上：k 取 0、1、3 时 20 张图全是最优解，k=4.5 有一半多开始错，k=6 全错，"
    "可节点数也从 1,400 掉到 111。感觉就像一条线，跨过去是快了，但答案不对了。")
zc, wc = d3["zero_cost"], d3["zero_cost"]["worst_case"]
r.p(f"后来我又想，要是地图里有不花钱的格子呢？那“每步至少 1”就不成立，h 会高估，A* 也就保不住"
    f"最优。造了 60 张含 35% 零代价格子的 15×15 图，有 {zc['suboptimal']} 张（{zc['rate']*100:.0f}%）"
    f"算出来是次优，平均差 {zc['mean_gap']}，最夸张的一张最优 {wc['optimal_cost']:.0f}、它给 "
    f"{wc['found_cost']:.0f}。奇怪的是这张它只扩展了 {wc['expanded_found']} 个节点，反而比算出最优的 "
    f"Dijkstra（{wc['expanded_optimal']} 个）少。想了想应该是 h 把搜索带偏了，光看快不快真看不出"
    f"算法对不对。")

# --------------------------------------------------------------------------- #
r.h1("四、题目三：Alpha-Beta 剪枝")
g, orand = d4["given"], d4["orders_random"]
r.p(f"题面那棵树，Minimax 和 Alpha-Beta 都算出来 5，说明剪枝没把结果改掉。Minimax 得把 "
    f"{g['minimax']['nodes']} 个节点全看一遍、算 {g['minimax']['leaves']} 个叶子；Alpha-Beta 只看 "
    f"{g['alpha_beta_natural']['nodes']} 个、算 {g['alpha_beta_natural']['leaves']} 个。我自己对着"
    f"树推了一遍过程：根（MAX）先算完左边得 α=5；左边 MIN 的第一个孩子是 5，β 就变成 5，"
    f"它第二个孩子（MAX）拿到窗口 (5, +∞)，算第一个叶子是 6，6 ≥ 5，父节点手里已经有更好的 5 "
    f"了，后面那个 9 就不用看了；右边 MIN 最后回 2，2 ≤ 5，但它是根最后一个孩子，没别的可剪。"
    f"这棵树太小，只省了一个叶子，看不出效果，所以我又随机生成了一些树来试。")
r.tab(["子节点顺序", "自然顺序", "最优优先", "最差优先", "随机", "不剪枝"],
      [["平均访问节点", f"{orand['natural']['nodes']:,.0f}", f"{orand['best_first']['nodes']:,.0f}",
        f"{orand['worst_first']['nodes']:,.0f}", f"{orand['random']['nodes']:,.0f}", "1,093"],
       ["平均剪枝次数", f"{orand['natural']['prunes']:,.0f}", f"{orand['best_first']['prunes']:,.0f}",
        f"{orand['worst_first']['prunes']:,.0f}", f"{orand['random']['prunes']:,.0f}", "—"]],
      "随机树（分支 3、深度 6，60 棵平均）下换顺序的效果")
r.p("这组数据里有个地方我卡了一下：最差优先剪枝次数最多（149 次），可访问节点也最多（992 个），"
    "反而是最优优先剪得最少（46 次）却最快（125 个）。数了一下剪掉的子树才明白，最差优先每次"
    "都在很深的地方剪掉一两个点，最优优先虽然剪得少，但每次在浅层一剪就是一整片。所以看的"
    "应该是剪在哪儿，不是剪了几次。另外随机顺序（412）和自然顺序（416）差不多，说明不特意"
    "排个序，光加剪枝基本没什么用。")

# --------------------------------------------------------------------------- #
r.h1("五、题目四：两个人抢宝藏")
poi, mat = d5["poi"], d5["matrix"]
r.p("先用前面的 A* 把 A、B 和四个宝藏两两之间的最小代价算出来，就是表 5。表是对称的，也顺便"
    "检查了一下 A* 没写反。能看出 A 离 T2 近（4）、B 离 T3 近（4），而 T4 离谁都远，偏偏值 7 分。")
r.tab(["起点＼终点"] + poi,
      [[poi[i]] + [f"{v:.0f}" for v in mat[i]] for i in range(6)],
      "六个点之间的距离",
      col_widths=[2.4 * cm] + [2.0 * cm] * 6)
r.p("状态里我记了双方位置、还剩哪些宝藏、各自分数和轮到谁。轮到的人挑一个宝藏 Ti，收益是"
    "宝藏分值减去走过去花的代价；走到深度 H 或者拿完了，就用 A 的分数减 B 的分数打分，A 想让"
    "它大，B 想让它小。")
r.p("<b>H=2 时 A 选 T2，收益差 -1；H=4 时选 T3，收益差 3</b>，跟预期一样，Minimax 和 "
    "Alpha-Beta 算出来完全相同。H=4 的走法：A 拿 T3（-1）→ B 拿 T1（+1）→ A 拿 T2（0）→ "
    "B 只能去拿 T4（-5），最后 (-1+0) - (1-5) = 3。")
fm = d5["first_move"]
r.tab(["深度", "首步 T1", "首步 T2", "首步 T3", "首步 T4"],
      [[f"H = {H}"] + [f"{fm[str(H)][t]:+.0f}" for t in ("T1", "T2", "T3", "T4")]
       for H in (1, 2, 3, 4)],
      "把每个宝藏当第一步时的收益差（正的对 A 有利）",
      col_widths=[3.0 * cm] + [3.2 * cm] * 4)
r.p("表 6 能看出深度为什么会让答案变：只看一步肯定选 T2（+2）；看两步 T2 还是最不差的（-1）；"
    "看满四步才发现该先拿 T3，自己先亏 1 分，但逼得 B 最后只能去拿远处的 T4 亏 5 分，算下来"
    "反而多 2 分。还有一点，H 是偶数时最后一手是 B，奇数时是 A 自己，所以不同深度的分数不能"
    "直接比大小，只能在同一行里比。")
gi, oc = d6["gain_impl"], d5["order_cmp"]
r.p(f"最后顺手改了下速度：H=4 一共要算 80 次收益，每次现跑 A* 要 {gi['naive']['time_ms']:.1f} ms；"
    f"位置反正只在 6 个点之间换，我就先把距离都存好，变成 {gi['precomputed']['time_ms']:.1f} ms。"
    f"再把子节点按收益从大到小排一下，要搜的节点从 {oc['natural']['ab_nodes']} 个降到 "
    f"{oc['gain']['ab_nodes']} 个。")

# --------------------------------------------------------------------------- #
r.h1("六、小结")
r.p("做完这次实验，几个印象比较深的地方：一是题面的小细节真的会坑人，第二题 E 不算代价这条"
    "我漏看了，白查了半天；二是同一个启发函数在不同地图上差别很大，单位代价时曼哈顿很好用，"
    "换成权值 1~9 就几乎没用了，系数调过头又会算错；三是 Alpha-Beta 光写剪枝不够，子节点"
    "怎么排几乎决定了它有没有用，这部分我一开始也没想到；四是博弈里看得深浅会改答案，"
    "只看眼前一步是 greedy，看到整局才能发现先吃点亏反而更好。")
r.p("代码都放在上面的 GitHub 仓库（homework2 分支）：main.py 是四道题的入口，src/ 下三个文件"
    "分别是 A*、博弈树和第四题，experiments/ 里是跑对比用的脚本和记下来的数据。跑 main.py "
    "就能看到四道题的输出和比对结果。", style="body0")

r.build()
print("report written:", OUT)
