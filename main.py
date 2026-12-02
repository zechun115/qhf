"""作业三：CIFAR-10 图像分类 —— 主实验入口。

运行方式见 README.md。整体流程：
  1. 加载 CIFAR-10，划分训练/验证/测试
  2. 训练主模型（ImprovedCNN），记录曲线、混淆矩阵、误分类样本
  3. 跑若干对比实验（基线网络 / 无增强 / 注意力 / 优化策略）
  4. 结果写入 results/，图表写入 figures/
"""

import argparse
import json
import os
import random
import time

import numpy as np
import torch

from src.dataset import build_loaders
from src.models import build_model, count_params
from src.train import train, evaluate, get_device
from src.eval_utils import (predictions_from_logits, per_class_accuracy,
                            confusion, collect_misclassified, GradCAM)
from src import visualize as viz

SEED = 42


def set_seed(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def run_one(cfg, data_dir, device, figures, results, save_artifacts=False):
    """按配置训练一个模型并评估，返回汇总字典。"""
    set_seed(SEED)
    print("\n" + "=" * 70)
    print("实验:", cfg["name"])
    print("=" * 70)

    train_ld, val_ld, test_ld, _ = build_loaders(
        data_dir, batch_size=cfg.get("batch_size", 128),
        augment=cfg.get("augment", True), seed=SEED)

    model = build_model(cfg["model"])
    n_params = count_params(model)
    print(f"模型: {cfg['model']}  参数量: {n_params:,}  增强: {cfg.get('augment', True)}")

    model, hist = train(
        model, train_ld, val_ld, epochs=cfg["epochs"],
        lr=cfg.get("lr", 0.01), weight_decay=cfg.get("wd", 5e-4),
        optimizer_name=cfg.get("optimizer", "sgd"),
        scheduler=cfg.get("scheduler", "cosine"),
        patience=cfg.get("patience", 0),
        amp=cfg.get("amp", False), device=device)

    # 测试集评估
    criterion = torch.nn.CrossEntropyLoss()
    test = evaluate(model, test_ld, criterion, device)
    y_pred = predictions_from_logits(test["logits"])
    y_true = test["labels"].numpy()
    accs, overall = per_class_accuracy(y_true, y_pred)
    cm = confusion(y_true, y_pred)
    print(f"=> 测试准确率 {overall*100:.2f}%  每类: " +
          " ".join(f"{n}:{a*100:.0f}" for n, a in zip(
              ["plane", "car", "bird", "cat", "deer", "dog", "frog", "horse", "ship", "truck"], accs)))

    summary = {
        "name": cfg["name"], "model": cfg["model"], "params": n_params,
        "augment": cfg.get("augment", True), "scheduler": cfg.get("scheduler", "cosine"),
        "optimizer": cfg.get("optimizer", "sgd"), "epochs_cfg": cfg["epochs"],
        "epochs_run": hist["epochs_run"], "best_val_acc": round(hist["best_val_acc"], 4),
        "test_acc": round(overall, 4), "per_class_acc": [round(a, 4) for a in accs],
        "confusion": cm.tolist(), "history": {k: v for k, v in hist.items()
                                              if isinstance(v, list)},
        "train_seconds": hist["train_seconds"],
    }

    # 保存主模型的权重与图表
    if save_artifacts:
        torch.save(model.state_dict(), os.path.join(results, "best_model.pth"))
        tag = cfg["name"]
        viz.plot_curves(hist, figures, tag)
        viz.plot_confusion(cm, figures, tag)
        viz.plot_confusion(cm, figures, tag, normalize=True)
        viz.plot_per_class(accs, figures, tag)

        imgs, ys, preds, confs = collect_misclassified(model, test_ld, device, max_n=16)
        viz.plot_misclassified(imgs, ys, preds, confs, figures, tag="mis")
        summary["misexamples"] = [
            {"true": y, "pred": p, "conf": round(c, 3)}
            for y, p, c in zip(ys, preds, confs)]

        # Grad-CAM：取一个误分类样本做热力图可视化（加分项）
        try:
            target = model.block3.net[4]  # 第三个卷积块里第二个卷积后的 BN/ReLU 之后
            cam_model = model
            im = imgs[0].unsqueeze(0).to(device) if imgs else None
            if im is not None:
                gc = GradCAM(cam_model, target)
                cam = gc(im, class_idx=preds[0] if preds else None)
                viz.plot_gradcam(imgs[0], cam, figures)
                summary["gradcam_sample"] = {
                    "true": ys[0], "pred": preds[0]}
        except Exception as e:
            print("  Grad-CAM 跳过:", e)

    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--epochs", type=int, default=None, help="覆盖所有实验的轮数")
    ap.add_argument("--quick", action="store_true", help="快速冒烟测试（每实验 1 轮）")
    ap.add_argument("--only", default=None, help="只跑指定实验名（逗号分隔）")
    a = ap.parse_args()

    os.makedirs("figures", exist_ok=True)
    os.makedirs("results", exist_ok=True)
    torch.set_num_threads(8)   # CPU 训练：8 线程在基准测试中最快
    set_seed()
    device = get_device()
    print("设备:", device)
    if device.type == "cuda":
        print("GPU:", torch.cuda.get_device_name(0))

    # 配置文件：主模型 + 若干对比
    # CPU 训练较慢：主模型给较多轮数，对比实验用较少轮数即可看出趋势。
    E = 1 if a.quick else (a.epochs or 15)   # 主模型轮数
    Ec = 1 if a.quick else (max(E // 2, 5))  # 对比实验轮数
    configs = [
        {"name": "main_improved", "model": "improved", "epochs": E,
         "augment": True, "scheduler": "cosine", "optimizer": "sgd", "lr": 0.01},
        {"name": "baseline_simple", "model": "simple", "epochs": Ec,
         "augment": True, "scheduler": "cosine", "optimizer": "sgd", "lr": 0.01},
        {"name": "no_augment", "model": "improved", "epochs": Ec,
         "augment": False, "scheduler": "cosine", "optimizer": "sgd", "lr": 0.01},
        {"name": "se_attention", "model": "se", "epochs": Ec,
         "augment": True, "scheduler": "cosine", "optimizer": "sgd", "lr": 0.01},
        {"name": "adam_step", "model": "improved", "epochs": Ec,
         "augment": True, "scheduler": "step", "optimizer": "adam", "lr": 1e-3},
    ]
    if a.only:
        only = set(a.only.split(","))
        configs = [c for c in configs if c["name"] in only]

    t0 = time.time()
    results_all = []
    for i, cfg in enumerate(configs):
        s = run_one(cfg, a.data_dir, device, "figures", "results",
                    save_artifacts=(cfg["name"] == "main_improved"))
        results_all.append(s)
        # 每个实验后立刻保存，避免中途失败丢失
        with open(os.path.join("results", "summary.json"), "w", encoding="utf-8") as f:
            json.dump({"seed": SEED, "device": str(device), "experiments": results_all},
                      f, ensure_ascii=False, indent=2)

    # 对比图
    names = [s["name"] for s in results_all]
    accs = [s["test_acc"] for s in results_all]
    viz.plot_compare(names, accs, "figures", "compare_all.png",
                     title="各实验设置测试准确率对比")

    print("\n全部完成，总耗时 %.1f 秒" % (time.time() - t0))
    print("结果: results/summary.json   图表: figures/")


if __name__ == "__main__":
    main()
