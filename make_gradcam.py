"""用已保存的最优权重生成 Grad-CAM 热力图（无需重训）。"""
import os
import json
import torch

from src.models import build_model
from src.dataset import build_loaders
from src.eval_utils import collect_misclassified, GradCAM
from src import visualize as viz
from src.train import get_device


def main():
    device = get_device()
    model = build_model("improved").to(device)
    state = torch.load(os.path.join("results", "best_model.pth"),
                       map_location=device, weights_only=True)
    model.load_state_dict(state)
    model.eval()

    _, _, test_ld, _ = build_loaders("data", batch_size=128, seed=42)
    imgs, ys, preds, confs = collect_misclassified(model, test_ld, device, max_n=8)
    print("误分类样本:", len(imgs))

    # 对最后一个卷积块的输出做 CAM
    target = model.block3
    im = imgs[0].unsqueeze(0).to(device)
    gc = GradCAM(model, target)
    cam = gc(im, class_idx=preds[0])
    viz.plot_gradcam(imgs[0], cam, "figures")
    print("Grad-CAM 生成完成: figures/gradcam.png")
    print(f"样本真实类别 {ys[0]}, 预测类别 {preds[0]}, 置信度 {confs[0]:.3f}")


if __name__ == "__main__":
    main()
