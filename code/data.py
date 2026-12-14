"""Multi30k 数据下载与预处理。

原始数据取自 multi30k 官方仓库（task1 raw），保持官方 train/valid/test 划分：
  train 29000 句、val 1014 句、test 1000 句（test_2016_flickr）。
"""
import gzip
import os
import re
import urllib.request
from collections import Counter

import torch
from torch.utils.data import DataLoader, Dataset

RAW_URL = "https://raw.githubusercontent.com/multi30k/dataset/master/data/task1/raw/{}.gz"
SPLIT_FILES = {
    "train": ("train.en", "train.de"),
    "val": ("val.en", "val.de"),
    "test": ("test_2016_flickr.en", "test_2016_flickr.de"),
}
PAD, UNK, SOS, EOS = 0, 1, 2, 3
SPECIALS = ["<pad>", "<unk>", "<sos>", "<eos>"]

# 简单正则分词：小写后按「连续字母数字」与「单字符标点」切分。
# 官方常用 spaCy 分词，这里用正则替代以保证零额外依赖、结果可复现。
_TOKEN_RE = re.compile(r"\w+|[^\w\s]", flags=re.UNICODE)


def tokenize(text: str):
    return _TOKEN_RE.findall(text.lower().strip())


def download(data_dir: str):
    """下载并解压 multi30k 六个原始文件（约 1.2MB）。已存在则跳过。"""
    os.makedirs(data_dir, exist_ok=True)
    for name in SPLIT_FILES:
        for fn in SPLIT_FILES[name]:
            out = os.path.join(data_dir, fn)
            if os.path.exists(out):
                continue
            url = RAW_URL.format(fn)
            tmp = out + ".gz"
            print(f"[data] 下载 {url}")
            urllib.request.urlretrieve(url, tmp)
            with gzip.open(tmp, "rb") as f, open(out, "wb") as g:
                g.write(f.read())
            os.remove(tmp)


def read_pairs(data_dir: str, split: str):
    """读取一个划分，返回 [(en_tokens, de_tokens), ...]。"""
    en_fn, de_fn = SPLIT_FILES[split]
    with open(os.path.join(data_dir, en_fn), encoding="utf-8") as f:
        src = [tokenize(l) for l in f if l.strip()]
    with open(os.path.join(data_dir, de_fn), encoding="utf-8") as f:
        tgt = [tokenize(l) for l in f if l.strip()]
    assert len(src) == len(tgt), f"{split} 两个语言行数不一致"
    return list(zip(src, tgt))


class Vocab:
    """词表：按频次取前 max_size，未登录词统一映射到 <unk>。"""

    def __init__(self, tokens_list, min_freq=2, max_size=None):
        counter = Counter()
        for toks in tokens_list:
            counter.update(toks)
        self.itos = list(SPECIALS)
        for tok, c in counter.most_common():
            if c < min_freq:
                break
            if max_size and len(self.itos) >= max_size:
                break
            self.itos.append(tok)
        self.stoi = {t: i for i, t in enumerate(self.itos)}

    def __len__(self):
        return len(self.itos)

    def encode(self, tokens, add_sos_eos=True):
        ids = [self.stoi.get(t, UNK) for t in tokens]
        return ([SOS] + ids + [EOS]) if add_sos_eos else ids

    def decode(self, ids):
        out = []
        for i in ids:
            if i == EOS:
                break
            if i in (PAD, SOS):
                continue
            out.append(self.itos[i] if i < len(self.itos) else "<unk>")
        return out


class TranslationDataset(Dataset):
    def __init__(self, pairs, src_vocab, tgt_vocab):
        self.data = [(src_vocab.encode(s), tgt_vocab.encode(t)) for s, t in pairs]

    def __len__(self):
        return len(self.data)

    def __getitem__(self, idx):
        return self.data[idx]


def make_collate(pad_idx=PAD):
    def collate(batch):
        src, tgt = zip(*batch)
        src_len = torch.tensor([len(s) for s in src])
        tgt_len = torch.tensor([len(t) for t in tgt])
        src_pad = torch.full((len(batch), src_len.max()), pad_idx, dtype=torch.long)
        tgt_pad = torch.full((len(batch), tgt_len.max()), pad_idx, dtype=torch.long)
        for i, (s, t) in enumerate(zip(src, tgt)):
            src_pad[i, :len(s)] = torch.tensor(s)
            tgt_pad[i, :len(t)] = torch.tensor(t)
        return src_pad, src_len, tgt_pad, tgt_len
    return collate


def build_loaders(data_dir, batch_size=128, min_freq=2):
    """返回 (loaders, vocabs, raw_pairs)。按长度分桶以减少 padding。"""
    download(data_dir)
    pairs = {s: read_pairs(data_dir, s) for s in SPLIT_FILES}
    src_vocab = Vocab([p[0] for p in pairs["train"]], min_freq=min_freq)
    tgt_vocab = Vocab([p[1] for p in pairs["train"]], min_freq=min_freq)

    loaders = {}
    for split in ["train", "val", "test"]:
        ds = TranslationDataset(pairs[split], src_vocab, tgt_vocab)
        if split == "train":
            # 训练集按源句长度排序后切 batch，再洗牌 batch 顺序（bucket by length）
            order = sorted(range(len(ds)), key=lambda i: len(ds[i][0]))
            batches = [order[i:i + batch_size] for i in range(0, len(order), batch_size)]
            loaders[split] = (ds, batches)
        else:
            loaders[split] = DataLoader(ds, batch_size=batch_size, shuffle=False,
                                        collate_fn=make_collate())
    return loaders, (src_vocab, tgt_vocab), pairs


class BucketBatcher:
    """训练用：长度分桶 + 每轮重新洗牌 batch 顺序。"""

    def __init__(self, dataset, batch_size, shuffle=True):
        self.ds = dataset
        self.bs = batch_size
        self.shuffle = shuffle
        self.collate = make_collate()
        self._build()

    def _build(self):
        order = sorted(range(len(self.ds)), key=lambda i: len(self.ds[i][0]))
        self.batches = [order[i:i + self.bs] for i in range(0, len(order), self.bs)]

    def __len__(self):
        return len(self.batches)

    def __iter__(self):
        idx = list(range(len(self.batches)))
        if self.shuffle:
            idx = torch.randperm(len(idx)).tolist()
        for b in idx:
            yield self.collate([self.ds[i] for i in self.batches[b]])
