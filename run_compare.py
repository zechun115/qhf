"""跑对比实验，并把结果合并进 results/summary.json。

主模型由 main.py --only main_improved 单独训练，本脚本跑其余 4 组对比，
读已有的 summary.json 并追加，最后重画总对比图。
"""

import argparse
import json
import os

import torch

from main import set_seed, run_one, SEED
from src.train import get_device
from src import visualize as viz

COMPARE = [
    {"name": "baseline_simple", "model": "simple", "augment": True,
     "scheduler": "cosine", "optimizer": "sgd", "lr": 0.01},
    {"name": "no_augment", "model": "improved", "augment": False,
     "scheduler": "cosine", "optimizer": "sgd", "lr": 0.01},
    {"name": "se_attention", "model": "se", "augment": True,
     "scheduler": "cosine", "optimizer": "sgd", "lr": 0.01},
    {"name": "adam_step", "model": "improved", "augment": True,
     "scheduler": "step", "optimizer": "adam", "lr": 1e-3},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--only", default=None)
    a = ap.parse_args()

    os.makedirs("figures", exist_ok=True)
    os.makedirs("results", exist_ok=True)
    torch.set_num_threads(8)
    set_seed()
    device = get_device()

    path = os.path.join("results", "summary.json")
    summary = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {
        "seed": SEED, "device": str(device), "experiments": []}
    existing = {e["name"]: e for e in summary["experiments"]}

    cfgs = COMPARE
    if a.only:
        want = set(a.only.split(","))
        cfgs = [c for c in COMPARE if c["name"] in want]

    for cfg in cfgs:
        if cfg["name"] in existing:
            print(f"跳过已完成的 {cfg['name']}")
            continue
        c = dict(cfg, epochs=a.epochs)
        s = run_one(c, a.data_dir, device, "figures", "results", save_artifacts=False)
        existing[s["name"]] = s
        summary["experiments"] = list(existing.values())
        json.dump(summary, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # 按固定顺序重排 + 重画对比图
    order = ["main_improved", "baseline_simple", "no_augment", "se_attention", "adam_step"]
    summary["experiments"] = [existing[n] for n in order if n in existing]
    json.dump(summary, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    label = {"main_improved": "主模型", "baseline_simple": "基线网络",
             "no_augment": "无增强", "se_attention": "SE注意力", "adam_step": "Adam+Step"}
    names = [label.get(e["name"], e["name"]) for e in summary["experiments"]]
    accs = [e["test_acc"] for e in summary["experiments"]]
    viz.plot_compare(names, accs, "figures", "compare_all.png",
                     title="各实验设置测试准确率对比")
    print("对比实验完成，summary 已更新")


if __name__ == "__main__":
    main()
