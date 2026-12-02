"""评估辅助：混淆矩阵、每类准确率、误分类样本、Grad-CAM。"""

import numpy as np
import torch
import torch.nn.functional as F
from sklearn.metrics import confusion_matrix

from .dataset import CLASSES


def per_class_accuracy(y_true, y_pred, num_classes=10):
    """返回每类准确率与总体准确率。"""
    accs = []
    for c in range(num_classes):
        mask = y_true == c
        accs.append(float((y_pred[mask] == c).mean()) if mask.any() else 0.0)
    return accs, float((y_true == y_pred).mean())


def predictions_from_logits(logits):
    return logits.argmax(dim=1).numpy()


def confusion(y_true, y_pred):
    return confusion_matrix(y_true, y_pred, labels=list(range(10)))


def collect_misclassified(model, test_ld, device, max_n=24):
    """收集误分类样本，返回 (图片tensor列表, 真实标签, 预测标签, 置信度)。"""
    model.eval()
    imgs, ys, preds, confs = [], [], [], []
    with torch.no_grad():
        for x, y in test_ld:
            out = model(x.to(device))
            prob = F.softmax(out, dim=1)
            p = prob.argmax(1).cpu()
            wrong = (p != y).nonzero().flatten().tolist()
            for i in wrong:
                if len(imgs) >= max_n:
                    return imgs, ys, preds, confs
                imgs.append(x[i])
                ys.append(int(y[i]))
                preds.append(int(p[i]))
                confs.append(float(prob[i, p[i]]))
    return imgs, ys, preds, confs


class GradCAM:
    """对指定卷积层做 Grad-CAM，返回归一化热力图 (H, W)。"""

    def __init__(self, model, target_layer):
        self.model = model
        self.target = target_layer
        self.activations = None
        self.grads = None
        self._fwd = self.target.register_forward_hook(self._hook_fwd)
        self._bwd = self.target.register_full_backward_hook(self._hook_bwd)

    def _hook_fwd(self, module, inp, out):
        # clone 避免 inplace ReLU 的 view 与自定义 Function 的反向冲突
        self.activations = out.detach().clone()

    def _hook_bwd(self, module, grad_in, grad_out):
        self.grads = grad_out[0].detach().clone()

    def __call__(self, x, class_idx=None):
        self.model.eval()
        self.model.zero_grad()
        logits = self.model(x)
        if class_idx is None:
            class_idx = logits.argmax(1).item()
        score = logits[0, class_idx]
        score.backward(retain_graph=True)

        weights = self.grads.mean(dim=(2, 3), keepdim=True)     # 全局平均梯度
        cam = (weights * self.activations).sum(dim=1, keepdim=True)
        cam = F.relu(cam)
        cam = F.interpolate(cam, size=(32, 32), mode="bilinear", align_corners=False)
        cam = cam.squeeze().cpu().numpy()
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        self._fwd.remove()
        self._bwd.remove()
        return cam
