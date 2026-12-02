"""把 HuggingFace 的 CIFAR-10 parquet 转成官网 python 版的 pickle 格式。

HF 数据集 uoft-cs/cifar10 每行: {'img': {'bytes': <PNG>, 'path': ...}, 'label': int}
转成 data/cifar-10-batches-py/ 下的 data_batch_1..5、test_batch、batches.meta，
与官网格式完全一致，供 src/dataset.py 直接读取。
"""

import io
import os
import pickle

import numpy as np
import pyarrow.parquet as pq
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "cifar-10-batches-py")
os.makedirs(OUT, exist_ok=True)

CLASSES = ["plane", "car", "bird", "cat", "deer",
           "dog", "frog", "horse", "ship", "truck"]


def read_parquet(path):
    table = pq.read_table(path)
    imgs = table.column("img").to_pylist()
    labels = np.array(table.column("label").to_pylist(), dtype=np.int64)
    data = np.empty((len(imgs), 3072), dtype=np.uint8)
    for i, item in enumerate(imgs):
        buf = item["bytes"] if isinstance(item, dict) else item
        with Image.open(io.BytesIO(buf)) as im:
            arr = np.asarray(im.convert("RGB"), dtype=np.uint8)  # 32x32x3
        data[i] = arr.transpose(2, 0, 1).reshape(-1)             # CHW 展平
    return data, labels


def dump_batch(path, data, labels):
    with open(path, "wb") as f:
        pickle.dump({"data": data, "labels": list(labels),
                     "filenames": [], "batch_label": ""}, f,
                    protocol=4)


def main():
    print("读取训练集 ...", flush=True)
    Xtr, ytr = read_parquet(os.path.join(HERE, "hf", "train.parquet"))
    print("  训练:", Xtr.shape, "每类:", np.bincount(ytr), flush=True)
    print("读取测试集 ...", flush=True)
    Xte, yte = read_parquet(os.path.join(HERE, "hf", "test.parquet"))
    print("  测试:", Xte.shape, "每类:", np.bincount(yte), flush=True)

    n = len(ytr) // 5
    for i in range(5):
        s, e = i * n, (i + 1) * n
        dump_batch(os.path.join(OUT, f"data_batch_{i+1}"), Xtr[s:e], ytr[s:e])
    dump_batch(os.path.join(OUT, "test_batch"), Xte, yte)
    with open(os.path.join(OUT, "batches.meta"), "wb") as f:
        pickle.dump({"label_names": CLASSES}, f, protocol=4)
    print("转换完成 ->", OUT, flush=True)


if __name__ == "__main__":
    main()
