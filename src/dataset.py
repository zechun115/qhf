"""CIFAR-10 数据加载与划分。

数据集为官网的 python 版本（cifar-10-python.tar.gz），解压后是若干个
用 pickle 序列化的 batch 文件。这里自己写加载器，不依赖 torchvision
在线下载，保证离线可复现。
"""

import os
import pickle
import random

import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms

CLASSES = ("plane", "car", "bird", "cat", "deer",
           "dog", "frog", "horse", "ship", "truck")

# CIFAR-10 训练集上统计得到的通道均值 / 标准差
MEAN = (0.4914, 0.4822, 0.4465)
STD = (0.2470, 0.2435, 0.2616)


def _unpickle(path):
    with open(path, "rb") as f:
        return pickle.load(f, encoding="latin1")


def load_raw(data_dir):
    """读取全部 batch，返回 (X, y)，X 为 N×3×32×32 的 uint8 数组。"""
    folder = os.path.join(data_dir, "cifar-10-batches-py")
    xs, ys = [], []
    for i in range(1, 6):
        d = _unpickle(os.path.join(folder, f"data_batch_{i}"))
        xs.append(d["data"])
        ys.extend(d["labels"])
    X_train = np.concatenate(xs, axis=0).reshape(-1, 3, 32, 32)
    y_train = np.array(ys, dtype=np.int64)

    t = _unpickle(os.path.join(folder, "test_batch"))
    X_test = t["data"].reshape(-1, 3, 32, 32)
    y_test = np.array(t["labels"], dtype=np.int64)
    return X_train, y_train, X_test, y_test


class CifarDataset(Dataset):
    """把 numpy 数组包装成 Dataset，仅在 __getitem__ 时转 PIL 再走 transform。"""

    def __init__(self, X, y, transform=None):
        self.X = X
        self.y = y
        self.transform = transform

    def __len__(self):
        return len(self.y)

    def __getitem__(self, idx):
        # numpy HWC，转成 PIL.Image 才能用 RandomCrop / RandomHorizontalFlip
        img = self.X[idx].transpose(1, 2, 0)
        img = transforms.ToPILImage()(img)
        if self.transform is not None:
            img = self.transform(img)
        return img, int(self.y[idx])


def train_transform(augment=True):
    """训练集预处理。augment=False 时只做归一化，用于消融实验。"""
    ops = []
    if augment:
        ops += [transforms.RandomCrop(32, padding=4),
                transforms.RandomHorizontalFlip(p=0.5)]
    ops += [transforms.ToTensor(), transforms.Normalize(MEAN, STD)]
    return transforms.Compose(ops)


def eval_transform():
    return transforms.Compose([transforms.ToTensor(), transforms.Normalize(MEAN, STD)])


def split_train_val(y, val_size=5000, seed=42):
    """把 50000 条训练数据固定打乱后划出验证集，返回两个下标数组。"""
    rng = np.random.RandomState(seed)
    idx = rng.permutation(len(y))
    return idx[val_size:], idx[:val_size]


def build_loaders(data_dir, batch_size=128, val_size=5000, augment=True,
                  seed=42, num_workers=0):
    X, y, Xte, yte = load_raw(data_dir)
    tr_idx, va_idx = split_train_val(y, val_size, seed)

    train_ds = CifarDataset(X[tr_idx], y[tr_idx], train_transform(augment))
    val_ds = CifarDataset(X[va_idx], y[va_idx], eval_transform())
    test_ds = CifarDataset(Xte, yte, eval_transform())

    g = torch.Generator().manual_seed(seed)
    train_ld = DataLoader(train_ds, batch_size=batch_size, shuffle=True,
                          num_workers=num_workers, generator=g)
    val_ld = DataLoader(val_ds, batch_size=batch_size, shuffle=False,
                        num_workers=num_workers)
    test_ld = DataLoader(test_ds, batch_size=batch_size, shuffle=False,
                         num_workers=num_workers)
    return train_ld, val_ld, test_ld, (Xte, yte)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    a = ap.parse_args()
    X, y, Xt, yt = load_raw(a.data_dir)
    print("train:", X.shape, y.shape, "test:", Xt.shape, yt.shape)
    print("每类训练样本数:", np.bincount(y))
