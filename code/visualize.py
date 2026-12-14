"""报告用图表生成。所有图统一风格，中文用微软雅黑。

注意：图会按 15–17 cm 的宽度放进 A4（版心 18.8 cm），所以画布不能太宽、
字号不能太小，否则缩放后正文里看不清。下面的 FS 就是按这个缩放比定的。
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.edgecolor"] = "#444444"
plt.rcParams["axes.linewidth"] = 0.9

C_RNN = "#2B6CB0"
C_TF = "#C05621"
LABEL = {"rnn": "RNN + Attention", "transformer": "Transformer"}

# 字号（画布 9 英寸宽 → 版心 17 cm，缩放约 0.72）
FS = dict(label=12.5, tick=11, title=13, legend=11, note=9.5)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _style(ax, xlabel="", ylabel="", title=""):
    ax.set_xlabel(xlabel, fontsize=FS["label"])
    ax.set_ylabel(ylabel, fontsize=FS["label"])
    if title:
        ax.set_title(title, fontsize=FS["title"], pad=6)
    ax.tick_params(labelsize=FS["tick"])
    ax.grid(alpha=0.25, linestyle="--", linewidth=0.7)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)


def fig_loss(res, out):
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.4), dpi=180)
    for name, color in [("rnn", C_RNN), ("transformer", C_TF)]:
        h = load(os.path.join(res, name, "summary.json"))["history"]
        ep = list(range(1, len(h["train_loss"]) + 1))
        axes[0].plot(ep, h["train_loss"], "--", color=color, alpha=0.45, lw=1.3)
        axes[0].plot(ep, h["val_loss"], "-o", color=color, ms=3.4, lw=1.7,
                     label=LABEL[name])
        pts = [(i + 1, b) for i, b in enumerate(h["val_bleu4"]) if b is not None]
        if pts:
            axes[1].plot([p[0] for p in pts], [p[1] for p in pts], "-o",
                         color=color, ms=4.2, lw=1.7, label=LABEL[name])
    axes[0].legend(fontsize=FS["legend"], frameon=False)
    _style(axes[0], "训练轮次", "损失", "(a) 训练 / 验证损失")
    _style(axes[1], "训练轮次", "BLEU-4", "(b) 验证集 BLEU-4")
    fig.tight_layout(w_pad=2.2)
    fig.savefig(os.path.join(out, "fig1_loss.png"), bbox_inches="tight")
    plt.close(fig)


def fig_time(res, out):
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.3), dpi=180)
    for name, color in [("rnn", C_RNN), ("transformer", C_TF)]:
        s = load(os.path.join(res, name, "summary.json"))
        h = s["history"]
        ep = list(range(1, len(h["epoch_time"]) + 1))
        axes[0].plot(ep, h["epoch_time"], "-o", color=color, ms=3.2, lw=1.6,
                     label=LABEL[name])
    axes[0].legend(fontsize=FS["legend"], frameon=False)
    _style(axes[0], "训练轮次", "单轮耗时 (s)", "(a) 每轮训练耗时")

    # (b) 测试集 1000 句的解码耗时：贪心 vs 束搜索
    methods = ["贪心", "束搜索"]
    top = 0.0
    for j, (name, color) in enumerate([("rnn", C_RNN), ("transformer", C_TF)]):
        m = load(os.path.join(res, name, "metrics.json"))
        vals = [m.get("greedy", {}).get("decode_seconds", 0),
                m.get("beam", {}).get("decode_seconds", 0)]
        top = max(top, max(vals))
        bars = axes[1].bar(np.arange(2) + (j - 0.5) * 0.34, vals, width=0.32,
                           color=color, label=LABEL[name])
        for b, v in zip(bars, vals):
            axes[1].annotate(f"{v:.0f}s", (b.get_x() + b.get_width() / 2, v),
                             textcoords="offset points", xytext=(0, 3),
                             ha="center", fontsize=FS["note"])
    axes[1].set_xticks(np.arange(2))
    axes[1].set_xticklabels(methods, fontsize=FS["label"])
    axes[1].set_ylim(0, top * 1.18)
    axes[1].legend(fontsize=FS["legend"], frameon=False)
    _style(axes[1], "", "解码 1000 句耗时 (s)", "(b) 测试集解码耗时")
    fig.tight_layout(w_pad=2.4)
    fig.savefig(os.path.join(out, "fig2_time.png"), bbox_inches="tight")
    plt.close(fig)


def fig_metrics(res, out):
    names = ["BLEU-1", "BLEU-2", "BLEU-4", "ROUGE-L", "BERTScore-F1"]
    short = ["BLEU-1", "BLEU-2", "BLEU-4", "ROUGE-L", "BERTScore"]
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.3), dpi=180)
    x = np.arange(len(names))
    w = 0.36
    top = 0.0
    for j, (name, color) in enumerate([("rnn", C_RNN), ("transformer", C_TF)]):
        m = load(os.path.join(res, name, "metrics.json")).get("greedy", {})
        if not m:
            continue
        vals = [m.get(n, 0) for n in names]
        top = max(top, max(vals))
        bars = axes[0].bar(x + (j - 0.5) * w, vals, width=w * 0.92, color=color,
                           label=LABEL[name])
        for b, v in zip(bars, vals):
            axes[0].annotate(f"{v:.1f}", (b.get_x() + b.get_width() / 2, v),
                             textcoords="offset points", xytext=(0, 3),
                             ha="center", fontsize=FS["note"] - 1.5)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(short, fontsize=FS["tick"] - 1)
    axes[0].set_ylim(0, top * 1.12 if top else 100)
    axes[0].legend(fontsize=FS["legend"], frameon=False)
    _style(axes[0], "", "分数", "(a) 贪心解码的各项指标")

    methods = ["贪心", "束搜索"]
    for j, (name, color) in enumerate([("rnn", C_RNN), ("transformer", C_TF)]):
        m = load(os.path.join(res, name, "metrics.json"))
        vals = [m["greedy"]["BLEU-4"], m.get("beam", {}).get("BLEU-4", 0)]
        bars = axes[1].bar(np.arange(2) + (j - 0.5) * 0.34, vals, width=0.32,
                           color=color, label=LABEL[name])
        for b, v in zip(bars, vals):
            axes[1].annotate(f"{v:.1f}", (b.get_x() + b.get_width() / 2, v),
                             textcoords="offset points", xytext=(0, 3),
                             ha="center", fontsize=FS["note"])
    axes[1].set_xticks(np.arange(2))
    axes[1].set_xticklabels(methods, fontsize=FS["label"])
    axes[1].legend(fontsize=FS["legend"], frameon=False)
    _style(axes[1], "", "BLEU-4", "(b) 贪心与束搜索对比")
    fig.tight_layout(w_pad=2.4)
    fig.savefig(os.path.join(out, "fig3_metrics.png"), bbox_inches="tight")
    plt.close(fig)


def fig_attn(res, out):
    path = os.path.join(res, "attn_rnn.npz")
    if not os.path.exists(path):
        return
    d = np.load(path, allow_pickle=True)
    attn = d["attn"]
    src = [str(t) for t in d["src"]]
    hyp = [str(t) for t in d["hyp"]]
    attn = attn[:len(hyp), :len(src)]
    fig, ax = plt.subplots(figsize=(7.0, 0.34 * len(hyp) + 1.5), dpi=180)
    im = ax.imshow(attn, aspect="auto", cmap="YlGnBu")
    ax.set_xticks(range(len(src)))
    ax.set_xticklabels(src, rotation=55, ha="right", fontsize=FS["tick"] - 1)
    ax.set_yticks(range(len(hyp)))
    ax.set_yticklabels(hyp, fontsize=FS["tick"] - 1)
    ax.set_xlabel("源句 token", fontsize=FS["label"])
    ax.set_ylabel("生成 token", fontsize=FS["label"])
    cb = fig.colorbar(im, ax=ax, fraction=0.030, pad=0.02)
    cb.ax.tick_params(labelsize=FS["tick"] - 2)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "fig4_attn.png"), bbox_inches="tight")
    plt.close(fig)


def fig_length(res, out):
    path = os.path.join(res, "length_bleu.json")
    if not os.path.exists(path):
        return
    d = load(path)
    fig, ax = plt.subplots(figsize=(5.4, 3.2), dpi=180)
    for name, color in [("rnn", C_RNN), ("transformer", C_TF)]:
        rows = d.get(name, [])
        if not rows:
            continue
        ax.plot([r["range"] for r in rows], [r["bleu4"] for r in rows], "-o",
                color=color, ms=4.2, lw=1.7, label=LABEL[name])
        for r in rows:
            ax.annotate(f'n={r["n"]}', (r["range"], r["bleu4"]),
                        textcoords="offset points", xytext=(0, 7),
                        ha="center", fontsize=FS["note"] - 1, color=color, alpha=0.85)
    _style(ax, "源句长度区间（词）", "BLEU-4", "不同长度句子的翻译质量")
    ax.legend(fontsize=FS["legend"], frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "fig5_length.png"), bbox_inches="tight")
    plt.close(fig)


def fig_grad(res, out):
    fig, ax = plt.subplots(figsize=(5.4, 3.2), dpi=180)
    for name, color in [("rnn", C_RNN), ("transformer", C_TF)]:
        h = load(os.path.join(res, name, "summary.json"))["history"]
        ep = list(range(1, len(h["grad_norm"]) + 1))
        ax.plot(ep, h["grad_norm"], "-o", color=color, ms=3.4, lw=1.5, label=LABEL[name])
    _style(ax, "训练轮次", "平均梯度范数（裁剪前）", "梯度范数随训练的变化")
    ax.legend(fontsize=FS["legend"], frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "fig6_grad.png"), bbox_inches="tight")
    plt.close(fig)


def fig_ablation(res, out):
    """warmup/初始化消融：Transformer 修复前（N(0,1) 初始化，仅 6 轮）与修复后对照。"""
    p_no_h = os.path.join(res, "transformer_nowarmup", "history.json")
    p_w_h = os.path.join(res, "transformer", "history.json")
    if not (os.path.exists(p_no_h) and os.path.exists(p_w_h)):
        return
    h_no = load(p_no_h)
    h_w = load(p_w_h)
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.1), dpi=180)

    axes[0].plot(range(1, len(h_no["val_loss"]) + 1), h_no["val_loss"], "-s",
                 color="#9B2C2C", ms=3.2, lw=1.5, label="修复前（N(0,1)，6 轮）")
    axes[0].plot(range(1, len(h_w["val_loss"]) + 1), h_w["val_loss"], "-o",
                 color=C_TF, ms=3.6, lw=1.8, label="修复后（xavier）")
    _style(axes[0], "训练轮次", "验证损失", "(a) 验证损失")

    for h, color, mk, lab in [(h_no, "#9B2C2C", "s", "修复前"), (h_w, C_TF, "o", "修复后")]:
        pts = [(i + 1, b) for i, b in enumerate(h["val_bleu4"]) if b is not None]
        if pts:
            axes[1].plot([p[0] for p in pts], [p[1] for p in pts], "-" + mk,
                         color=color, ms=3.2, lw=1.5, label=lab)
    _style(axes[1], "训练轮次", "验证集 BLEU-4", "(b) 验证集 BLEU-4")

    axes[2].plot(range(1, len(h_no["grad_norm"]) + 1), h_no["grad_norm"], "-s",
                 color="#9B2C2C", ms=3.2, lw=1.5, label="修复前")
    axes[2].plot(range(1, len(h_w["grad_norm"]) + 1), h_w["grad_norm"], "-o",
                 color=C_TF, ms=3.6, lw=1.8, label="修复后")
    _style(axes[2], "训练轮次", "平均梯度范数", "(c) 梯度范数（裁剪前）")

    axes[0].legend(fontsize=FS["legend"] - 2, frameon=False, loc="upper right")
    fig.tight_layout(w_pad=1.8)
    fig.savefig(os.path.join(out, "fig7_ablation.png"), bbox_inches="tight")
    plt.close(fig)


def main(res, out):
    os.makedirs(out, exist_ok=True)
    fig_loss(res, out)
    fig_time(res, out)
    fig_metrics(res, out)
    fig_attn(res, out)
    fig_length(res, out)
    fig_grad(res, out)
    fig_ablation(res, out)


if __name__ == "__main__":
    main("results", "figures")
