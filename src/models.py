"""本次作业用到的几个 CNN 模型。

- SimpleCNN：最基础的两层卷积网络，作为对照基线
- ImprovedCNN：加入 BatchNorm、Dropout、更多卷积层的主模型
- SEBlock / SEImprovedCNN：在主模型上加入通道注意力（SE），用于加分项的对比
"""

import torch
import torch.nn as nn
import torch.nn.functional as F


class SimpleCNN(nn.Module):
    """基线：卷积 -> 池化 -> 卷积 -> 池化 -> 全连接。"""

    def __init__(self, num_classes=10):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 32, 3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, 3, padding=1)
        self.pool = nn.MaxPool2d(2, 2)
        self.fc1 = nn.Linear(64 * 8 * 8, 256)
        self.fc2 = nn.Linear(256, num_classes)

    def forward(self, x):
        x = self.pool(F.relu(self.conv1(x)))       # 32 -> 16
        x = self.pool(F.relu(self.conv2(x)))       # 16 -> 8
        x = x.view(x.size(0), -1)
        x = F.relu(self.fc1(x))
        return self.fc2(x)


class SEBlock(nn.Module):
    """Squeeze-and-Excitation 通道注意力：先全局池化，再学每个通道的权重。"""

    def __init__(self, channels, reduction=16):
        super().__init__()
        self.fc1 = nn.Linear(channels, max(channels // reduction, 4))
        self.fc2 = nn.Linear(max(channels // reduction, 4), channels)

    def forward(self, x):
        b, c, _, _ = x.size()
        s = F.adaptive_avg_pool2d(x, 1).view(b, c)
        s = F.relu(self.fc1(s))
        s = torch.sigmoid(self.fc2(s)).view(b, c, 1, 1)
        return x * s


class ConvBlock(nn.Module):
    """卷积块：Conv-BN-ReLU-Conv-BN-ReLU-MaxPool-Dropout。"""

    def __init__(self, in_ch, out_ch, drop=0.15):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(in_ch, out_ch, 3, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_ch, out_ch, 3, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2, 2),
            nn.Dropout2d(drop),
        )

    def forward(self, x):
        return self.net(x)


class ImprovedCNN(nn.Module):
    """主模型：三个卷积块 + 全局平均池化 + 全连接。

    相比基线：更深（6 个卷积层）、有 BatchNorm 稳定训练、有 Dropout 抑制过拟合，
    用全局平均池化替代大全连接以减少参数量。
    """

    def __init__(self, num_classes=10, use_se=False, drop=0.15):
        super().__init__()
        self.block1 = ConvBlock(3, 64, drop)
        self.block2 = ConvBlock(64, 128, drop)
        self.block3 = ConvBlock(128, 256, drop)
        self.se = SEBlock(256) if use_se else None
        self.fc = nn.Sequential(
            nn.AdaptiveAvgPool2d(1),
            nn.Flatten(),
            nn.Linear(256, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(drop),
            nn.Linear(128, num_classes),
        )

    def forward(self, x, return_feat=False):
        x = self.block1(x)     # 32 -> 16
        x = self.block2(x)     # 16 -> 8
        x = self.block3(x)     # 8  -> 4
        if self.se is not None:
            x = self.se(x)
        if return_feat:
            return x, self.fc(x)
        return self.fc(x)


def build_model(name, num_classes=10):
    """按名字创建模型，方便实验脚本统一调用。"""
    name = name.lower()
    if name == "simple":
        return SimpleCNN(num_classes)
    if name == "improved":
        return ImprovedCNN(num_classes)
    if name in ("se", "se_improved", "attention"):
        return ImprovedCNN(num_classes, use_se=True)
    raise ValueError(f"未知模型: {name}")


def count_params(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


if __name__ == "__main__":
    for n in ("simple", "improved", "se"):
        m = build_model(n)
        print(f"{n:10s} 参数量: {count_params(m):,}")
        x = torch.randn(2, 3, 32, 32)
        print("  输出 shape:", tuple(m(x).shape))
