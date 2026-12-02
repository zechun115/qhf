"""训练与评估工具：训练循环、学习率调度、早停、指标记录。"""

import copy
import time

import torch
import torch.nn as nn
from torch.optim.lr_scheduler import CosineAnnealingLR, StepLR, MultiStepLR


def get_device():
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def make_scheduler(optimizer, name, epochs, milestones=None):
    """根据名字构造学习率调度器。"""
    if name == "cosine":
        return CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-5)
    if name == "step":
        return StepLR(optimizer, step_size=max(epochs // 3, 1), gamma=0.1)
    if name == "multistep":
        ms = milestones or [int(epochs * 0.5), int(epochs * 0.75)]
        return MultiStepLR(optimizer, milestones=ms, gamma=0.1)
    return None  # constant


def train_one_epoch(model, loader, criterion, optimizer, device, amp=False):
    model.train()
    total_loss, correct, n = 0.0, 0, 0
    scaler = torch.amp.GradScaler("cuda", enabled=amp)
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        optimizer.zero_grad(set_to_none=True)
        with torch.amp.autocast("cuda", enabled=amp):
            out = model(x)
            loss = criterion(out, y)
        scaler.scale(loss).backward()
        scaler.step(optimizer)
        scaler.update()
        total_loss += loss.item() * y.size(0)
        correct += (out.argmax(1) == y).sum().item()
        n += y.size(0)
    return total_loss / n, correct / n


@torch.no_grad()
def evaluate(model, loader, criterion, device):
    model.eval()
    total_loss, correct, n = 0.0, 0, 0
    all_logits, all_labels = [], []
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        out = model(x)
        loss = criterion(out, y)
        total_loss += loss.item() * y.size(0)
        correct += (out.argmax(1) == y).sum().item()
        n += y.size(0)
        all_logits.append(out.cpu())
        all_labels.append(y.cpu())
    return {
        "loss": total_loss / n,
        "acc": correct / n,
        "logits": torch.cat(all_logits),
        "labels": torch.cat(all_labels),
    }


def train(model, train_ld, val_ld, epochs, lr=0.01, weight_decay=5e-4,
          optimizer_name="sgd", scheduler="cosine", patience=0,
          amp=False, device=None, verbose=True):
    """完整训练流程，返回 (训练好的模型, 历史字典)。

    历史字典记录每个 epoch 的 train/val loss、acc、学习率；若触发早停，
    会恢复验证准确率最高的权重。
    """
    device = device or get_device()
    model = model.to(device)
    criterion = nn.CrossEntropyLoss()
    if optimizer_name.lower() == "adam":
        optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=weight_decay)
    else:
        optimizer = torch.optim.SGD(model.parameters(), lr=lr, momentum=0.9,
                                    weight_decay=weight_decay, nesterov=True)
    sched = make_scheduler(optimizer, scheduler, epochs)

    hist = {"train_loss": [], "train_acc": [], "val_loss": [],
            "val_acc": [], "lr": []}
    best_acc, best_state, wait = 0.0, None, 0
    t0 = time.time()

    for ep in range(1, epochs + 1):
        cur_lr = optimizer.param_groups[0]["lr"]
        tr_loss, tr_acc = train_one_epoch(model, train_ld, criterion, optimizer, device, amp)
        val = evaluate(model, val_ld, criterion, device)
        if sched is not None:
            sched.step()

        for k, v in (("train_loss", tr_loss), ("train_acc", tr_acc),
                     ("val_loss", val["loss"]), ("val_acc", val["acc"]), ("lr", cur_lr)):
            hist[k].append(v)

        improved = val["acc"] > best_acc + 1e-6
        if improved:
            best_acc = val["acc"]
            best_state = copy.deepcopy(model.state_dict())
            wait = 0
        else:
            wait += 1

        if verbose:
            print(f"epoch {ep:2d}/{epochs}  lr {cur_lr:.5f}  "
                  f"train {tr_loss:.4f}/{tr_acc*100:5.2f}%  "
                  f"val {val['loss']:.4f}/{val['acc']*100:5.2f}%"
                  f"{'  *' if improved else ''}")

        if patience and wait >= patience:
            if verbose:
                print(f"早停：连续 {patience} 轮验证准确率未提升")
            break

    if best_state is not None:
        model.load_state_dict(best_state)  # 恢复最优权重
    hist["best_val_acc"] = best_acc
    hist["epochs_run"] = len(hist["train_loss"])
    hist["train_seconds"] = round(time.time() - t0, 1)
    return model, hist
