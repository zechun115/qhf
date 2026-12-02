# 当代人工智能 · 作业三：CIFAR-10 图像分类

用 PyTorch 从零设计一个 CNN，在 CIFAR-10 上完成训练、验证与测试，并做若干对比实验。

代码仓库：<https://github.com/zechun115/qhf/tree/homework3>（分支 `homework3`）

## 一、环境依赖

- Python 3.13
- PyTorch + torchvision
- numpy、matplotlib、scikit-learn、tqdm

```bash
pip install torch torchvision numpy matplotlib scikit-learn tqdm
```

## 二、数据集准备

CIFAR-10 官网：<https://www.cs.toronto.edu/~kriz/cifar.html>

下载 python 版本并解压到 `data/` 目录：

```bash
# 下载 cifar-10-python.tar.gz（约 170MB）放到 data/ 下，然后：
cd data
tar -xzf cifar-10-python.tar.gz
# 得到 data/cifar-10-batches-py/ 目录
```

## 三、运行

```bash
# ① 训练主模型（15 轮，生成曲线/混淆矩阵/误分类样本，并保存最优权重）
python main.py --only main_improved --epochs 15

# ② 训练 4 组对比实验（各 5 轮，结果追加进 summary.json 并重画对比图）
python run_compare.py --epochs 5

# ③ 用最优权重生成 Grad-CAM 热力图（无需重训，约 20 秒）
python make_gradcam.py

# ④ 生成实验报告 PDF（读取 results/summary.json + figures/ 里的图）
python report/make_report_student.py

# 其它有用命令
python main.py --quick          # 快速冒烟测试（每实验 1 轮）
python src/models.py            # 查看三个模型的参数量
```

说明：CPU 训练较慢，故把主模型和对比实验拆成两条命令，可分别运行；
结果全部汇总到 `results/summary.json`，报告脚本从它读取数据，改数据后重跑 ④ 即可。
所有随机实验固定随机种子 42，结果可复现。

## 四、文件结构

```
├── main.py                    # 主实验入口：训练、评估、对比、导出结果
├── src/
│   ├── dataset.py             # CIFAR-10 加载、训练/验证划分、数据增强
│   ├── models.py              # SimpleCNN / ImprovedCNN / 带 SE 注意力的版本
│   ├── train.py               # 训练循环、学习率调度、早停
│   ├── eval_utils.py          # 混淆矩阵、每类准确率、误分类样本、Grad-CAM
│   └── visualize.py           # 训练曲线、混淆矩阵、各类准确率、对比图
├── run_compare.py             # 4 组对比实验，结果合并进 summary.json
├── make_gradcam.py            # 用保存的权重生成 Grad-CAM 热力图
├── report/make_report_student.py  # 生成实验报告 PDF（学生口吻，A4 四页）
├── report/make_report.py      # 旧正式版报告脚本（备份）
├── data/                      # CIFAR-10 数据集（parquet 原文件 + 转换脚本 + batches）
├── figures/                   # 生成的图表（曲线、混淆矩阵、对比图、Grad-CAM 等）
├── results/                   # summary.json + 训练日志 + 模型权重 best_model.pth
└── 实验报告_图像分类_邱浩峰_10245501462.pdf
```

## 五、实验设置

- 数据划分：50000 训练集中固定划出 5000 作验证集，10000 测试集独立评估。
- 数据增强：训练集随机裁剪（padding=4）+ 随机水平翻转；验证/测试只做归一化。
- 归一化：均值 (0.4914, 0.4822, 0.4465)，标准差 (0.2470, 0.2435, 0.2616)。
- 主模型 ImprovedCNN：3 个卷积块（每块 2 个卷积 + BN + ReLU + 池化 + Dropout）+ 全局平均池化 + 全连接。
- 对比实验：基线 SimpleCNN、去掉数据增强、加 SE 通道注意力、Adam + StepLR 优化策略。
- 评价体系：测试集总准确率、每类准确率、混淆矩阵、误分类样本分析、Grad-CAM 可视化。

## 六、实测结果

| 实验设置 | 网络 | 数据增强 | 轮数 | 测试集准确率 |
| --- | --- | --- | --- | --- |
| 主模型 | ImprovedCNN | 是 | 15 | **82.76%** |
| 基线网络 | SimpleCNN | 是 | 5 | 67.28% |
| 无数据增强 | ImprovedCNN | 否 | 5 | 73.94% |
| SE 注意力 | SE-ImprovedCNN | 是 | 5 | 68.85% |
| Adam + StepLR | ImprovedCNN | 是 | 5 | 62.54% |

主模型每类准确率：飞机 85.3%、汽车 91.8%、鸟 67.5%、猫 64.1%、鹿 82.2%、
狗 76.8%、青蛙 90.2%、马 86.2%、船 91.2%、卡车 92.3%。

注：对比实验为节省 CPU 时间只训 5 轮，绝对值偏低，主要用于同轮数下的相对比较。
