"""组装报告：读结果 → 生成 report.pdf。"""
import json
import os
import sys

from reportlab.lib.units import cm
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Spacer,
                                Table, TableStyle, PageBreak)
from reportlab.lib import colors

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_report as B
import content as C
from build_report import OUT, RES, data_table, load, p


def metrics_of(name):
    return load(os.path.join(RES, name, "metrics.json"), {}) or {}


def summary_of(name):
    return load(os.path.join(RES, name, "summary.json"), {}) or {}


def build():
    rnn_s, tf_s = summary_of("rnn"), summary_of("transformer")
    rnn_m, tf_m = metrics_of("rnn"), metrics_of("transformer")

    doc = BaseDocTemplate(OUT, pagesize=B.A4,
                          leftMargin=1.2 * cm, rightMargin=1.0 * cm,
                          topMargin=2.5 * cm - 0.6 * cm, bottomMargin=2.12 * cm - 0.4 * cm,
                          title="Seq2Seq 模型的设计与实现",
                          author="邱浩峰 10245501462")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")

    def deco(canv, doc_):
        canv.saveState()
        canv.setFont("Song", 12)
        canv.drawCentredString(B.A4[0] / 2, 0.95 * cm, str(doc_.page))
        canv.restoreState()

    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=deco)])

    st = []
    st += C.cover()
    st += C.sec_purpose()
    st += C.sec_env()
    st += C.sec_theory()

    # 表 1：配置与参数量
    tbl1 = data_table([
        ["项目", "RNN Seq2Seq", "Transformer Seq2Seq"],
        ["词表（源/目标）", "5 898 / 7 882", "5 898 / 7 882"],
        ["Embedding 维度", "320", "256"],
        ["隐层 / 模型维度", "GRU 320（1 层）", "d_model 256，8 头"],
        ["编码器 / 解码器层数", "1 / 1", "2 / 2"],
        ["前馈维度", "—", "512"],
        ["Dropout", "0.3", "0.1"],
        ["输出层权重共享", "是", "是"],
        ["参数量", f"{rnn_s.get('params', 0)/1e6:.2f} M", f"{tf_s.get('params', 0)/1e6:.2f} M"],
    ], [4.2, 5.2, 5.6], header=True)
    st += C.sec_method(tbl1)
    st += C.sec_results(rnn_m, tf_m, rnn_s, tf_s)
    st += C.sec_summary(rnn_m, tf_m)
    st += C.sec_appendix()

    doc.build(st)
    print(f"报告已生成: {OUT}（共 {doc.page} 页）")


if __name__ == "__main__":
    build()
