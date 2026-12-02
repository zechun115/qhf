"""绘图：训练曲线、混淆矩阵、误分类样本、Grad-CAM、对比柱状图。"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch

from .dataset import CLASSES, MEAN, STD

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 130

C_BLUE, C_RED, C_GREEN = "#2E5EAA", "#C0392B", "#27865B"


def _save(fig, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_curves(hist, out_dir, tag="main"):
    """训练 / 验证的 loss 与 accuracy 曲线，两张图。"""
    ep = np.arange(1, len(hist["train_loss"]) + 1)

    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    ax.plot(ep, hist["train_loss"], "-o", ms=3, color=C_BLUE, label="训练 loss")
    ax.plot(ep, hist["val_loss"], "-s", ms=3, color=C_RED, label="验证 loss")
    ax.set_xlabel("epoch"); ax.set_ylabel("交叉熵损失")
    ax.set_title("训练与验证损失曲线"); ax.legend(); ax.grid(alpha=0.3)
    _save(fig, os.path.join(out_dir, f"{tag}_loss.png"))

    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    ax.plot(ep, np.array(hist["train_acc"]) * 100, "-o", ms=3, color=C_BLUE, label="训练准确率")
    ax.plot(ep, np.array(hist["val_acc"]) * 100, "-s", ms=3, color=C_RED, label="验证准确率")
    ax.set_xlabel("epoch"); ax.set_ylabel("准确率 (%)")
    ax.set_title("训练与验证准确率曲线"); ax.legend(); ax.grid(alpha=0.3)
    _save(fig, os.path.join(out_dir, f"{tag}_acc.png"))


def plot_confusion(cm, out_dir, tag="main", normalize=False):
    fig, ax = plt.subplots(figsize=(7.6, 6.2))
    data = cm.astype(float)
    if normalize:
        row = data.sum(axis=1, keepdims=True)
        data = data / np.where(row == 0, 1, row)
    im = ax.imshow(data, cmap="Blues")
    ax.set_xticks(range(10)); ax.set_yticks(range(10))
    ax.set_xticklabels(CLASSES, rotation=45, ha="right", fontsize=9)
    ax.set_yticklabels(CLASSES, fontsize=9)
    ax.set_xlabel("预测类别"); ax.set_ylabel("真实类别")
    ax.set_title("混淆矩阵" + ("（按行归一化）" if normalize else "（样本数）"))
    for i in range(10):
        for j in range(10):
            v = data[i, j]
            if normalize:
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.5,
                        color="white" if v > 0.5 else "black")
            else:
                ax.text(j, i, int(cm[i, j]), ha="center", va="center", fontsize=7.5,
                        color="white" if v > cm.max() * 0.55 else "black")
    fig.colorbar(im, ax=ax, shrink=0.82)
    _save(fig, os.path.join(out_dir, f"{tag}_confusion{'_norm' if normalize else ''}.png"))


def plot_per_class(accs, out_dir, tag="main"):
    fig, ax = plt.subplots(figsize=(8.2, 3.8))
    bars = ax.bar(range(10), np.array(accs) * 100, color=C_BLUE)
    for b, v in zip(bars, accs):
        ax.text(b.get_x() + b.get_width() / 2, v * 100 + 0.6, f"{v*100:.1f}",
                ha="center", fontsize=8)
    ax.set_xticks(range(10)); ax.set_xticklabels(CLASSES, rotation=30, ha="right")
    ax.set_ylabel("准确率 (%)"); ax.set_ylim(0, 105)
    ax.set_title("各类别测试准确率"); ax.grid(axis="y", alpha=0.3)
    _save(fig, os.path.join(out_dir, f"{tag}_perclass.png"))


def _denorm(t):
    """反归一化，还原成可显示的 [0,1] 图像。"""
    mean = torch.tensor(MEAN).view(3, 1, 1)
    std = torch.tensor(STD).view(3, 1, 1)
    return torch.clamp(t.cpu() * std + mean, 0, 1)


def plot_misclassified(imgs, ys, preds, confs, out_dir, tag="mis", max_n=16):
    n = min(len(imgs), max_n)
    if n == 0:
        return
    cols = 4
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(9, rows * 2.3))
    axes = np.array(axes).reshape(-1)
    for i in range(n):
        ax = axes[i]
        ax.imshow(_denorm(imgs[i]).permute(1, 2, 0))
        ax.set_title(f"真:{CLASSES[ys[i]]} 预测:{CLASSES[preds[i]]}\n置信{confs[i]:.2f}",
                     fontsize=8, color=C_RED)
        ax.axis("off")
    for j in range(n, len(axes)):
        axes[j].axis("off")
    fig.suptitle("测试集上的部分误分类样本", fontsize=12)
    _save(fig, os.path.join(out_dir, f"{tag}_samples.png"))


def plot_gradcam(orig, cam, out_dir, tag="gradcam"):
    """并排显示原图与热力图叠加。"""
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 3.0))
    axes[0].imshow(_denorm(orig).permute(1, 2, 0)); axes[0].set_title("原图")
    axes[1].imshow(_denorm(orig).permute(1, 2, 0))
    axes[1].imshow(cam, cmap="jet", alpha=0.5)
    axes[1].set_title("Grad-CAM 热力图")
    for ax in axes:
        ax.axis("off")
    _save(fig, os.path.join(out_dir, f"{tag}.png"))


def plot_compare(names, accs, out_dir, filename="compare_arch.png",
                 title="不同设置的测试准确率对比", ylabel="测试准确率 (%)"):
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    vals = np.array(accs) * 100
    colors = [C_BLUE, C_GREEN, C_RED, "#8E6BBF", "#D68910"]
    bars = ax.bar(range(len(names)), vals, color=colors[:len(names)])
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.4, f"{v:.2f}", ha="center", fontsize=9)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names, rotation=15, ha="right", fontsize=9)
    ax.set_ylabel(ylabel); ax.set_ylim(min(vals) - 6, max(vals) + 6)
    ax.set_title(title); ax.grid(axis="y", alpha=0.3)
    _save(fig, os.path.join(out_dir, filename))
