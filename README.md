# 当代人工智能 · 作业四：Seq2Seq 模型的设计与实现

在 Multi30k（英→德）上实现并对比两种序列到序列模型：

- **RNN Seq2Seq**：单层 GRU Encoder + GRU Decoder + Luong Attention（general 打分）
- **Transformer Seq2Seq**：自己实现的 Sinusoidal 位置编码 + `nn.TransformerEncoder/Decoder`（含因果掩码、padding mask、weight tying）

两种模型词表、参数量尽量对齐（6.26M vs 6.17M），用同一套数据划分、同一套评测指标比较训练效率与翻译质量。

## 一、目录结构

```
.
├── code/
│   ├── data.py          # 数据下载、正则分词、词表、长度分桶的批处理
│   ├── models.py        # GRU+Attention / Transformer 两个 Seq2Seq 模型
│   ├── train.py         # 训练循环、验证、贪心/束搜索解码
│   ├── metrics.py       # BLEU-1/2/4、ROUGE-L、BERTScore
│   ├── visualize.py     # 报告图表（曲线、注意力、长度分组、初始化消融）
│   ├── bench_threads.py # 线程数对单步耗时的影响（用于确定 set_num_threads）
│   └── main.py          # 命令行入口
├── requirements.txt
└── README.md
```

## 二、环境

- Python 3.13，PyTorch 2.x（**CPU 即可**，全部实验在 28 核 CPU 上完成）
- 其它依赖见 `requirements.txt`

```bash
pip install -r requirements.txt
```

## 三、运行方式（可复现）

```bash
# 0) 下载数据（自动拉到 ./data，约 1.2MB；也可离线放置同名文件）
python code/main.py data

# 1) 训练两个模型（结果写入 results/<model>/，各约 37 分钟）
python code/main.py train --model rnn
python code/main.py train --model transformer

# 2) 测试集评测：贪心 + 束搜索，输出 BLEU / ROUGE-L / BERTScore
python code/main.py eval --model rnn
python code/main.py eval --model transformer

# 3) 长度分组分析与注意力矩阵导出
python code/main.py analyze

# 4) 生成报告图表（写入 figures/）
python code/main.py figures
```

说明：

- 数据集按官方 `train / val / test` 划分使用，**未重新切分**；`test` 采用官方 `test_2016_flickr` 的 1000 句。
- 所有随机性固定 `seed=42`（初始化、batch 顺序）。
- BERTScore 按作业要求使用 `microsoft/deberta-large-mnli` 作 backbone、默认参数，取 Average F1。首次运行会自动下载该模型（约 1.5GB），可用 `--no-bertscore` 跳过。
- `metrics.py` 里对 `bert_score` 打了一个小补丁：deberta 的 tokenizer `model_max_length` 约 1e30，新版 tokenizers 会在 `enable_truncation` 时溢出，这里把它钳制到 512。
- 训练在 CPU 上运行，单模型约 37 分钟（10 轮）。

## 四、主要超参数

| 项目 | RNN | Transformer |
|---|---|---|
| 词表（源 / 目标） | 5 898 / 7 882（频次 ≥2） | 同左 |
| embedding | 320 | 256 |
| 隐藏层 / 模型维度 | GRU 320（单层） | d_model 256，8 头 |
| 层数 | Encoder 1 + Decoder 1 | Encoder 2 + Decoder 2 |
| 前馈维度 | — | 512 |
| Dropout | 0.3 | 0.1 |
| 输出层共享词嵌入 | 是 | 是 |
| 初始化 | 默认 | xavier_uniform（见下方说明） |
| 优化器 | Adam 1.5e-3 | Adam 5e-4 + 前 300 步线性 warmup |
| batch | 128（按长度分桶） | 同左 |
| label smoothing / 梯度裁剪 | 0.1 / 1.0 | 0.1 / 1.0 |
| 训练轮数 | 10 | 10 |
| 参数量 | 6.26 M | 6.17 M |

## 五、实验结果

测试集 1000 句（贪心解码）：

| 模型 | BLEU-1 | BLEU-2 | BLEU-4 | ROUGE-L | BERTScore-F1 |
|---|---|---|---|---|---|
| RNN + Attention | 58.01 | 43.12 | 26.29 | 57.22 | 76.51 |
| Transformer | 60.22 | 47.83 | 32.50 | 63.43 | 81.11 |
| RNN（束搜索） | 59.10 | 44.61 | 27.77 | 58.41 | — |
| Transformer（束搜索） | 63.77 | 51.16 | 35.34 | 64.36 | — |

训练 10 轮，两个模型总耗时都约 36.9 分钟（单轮 218.9 s 与 209.1 s）；测试集解码耗时 RNN 3.1 s、Transformer 22.9 s（贪心），束搜索分别为 176 s 与 632 s。

## 六、一个值得记录的坑

Transformer 最初直接用 `nn.Embedding` 默认的 N(0,1) 初始化，前向里还有 `√d_model` 的缩放，初始激活标准差到了 16 左右，训练首轮损失 17.4（随机基线只有 ln 7882 ≈ 8.97），6 轮后 BLEU-4 仍只有 8.6，梯度范数一直在 7 以上。

改成原论文的 `xavier_uniform` 后（初始交叉熵 8.91，正好等于均匀分布基准），同一份代码首轮损失降到 6.68，10 轮后验证 BLEU-4 达到 38.24。`results/transformer_nowarmup/` 保留了修复前的对照曲线，`visualize.py` 里的 `fig7_ablation.png` 就是这两条曲线的对比。
