"""实测不同 torch 线程数下单步训练耗时（给报告里“固定 8 线程”的说法做支撑）。

用法（在项目根目录）：python code/bench_threads.py [rnn|transformer]
"""
import os
import sys
import time

import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from data import BucketBatcher, build_loaders   # noqa: E402
from models import build_model, count_params    # noqa: E402

CFG = {
    "rnn": dict(emb_dim=320, hidden=320, dropout=0.3),
    "transformer": dict(d_model=256, nhead=8, num_enc=2, num_dec=2,
                        dim_ff=512, dropout=0.1),
}


def one_step(model, batch, crit):
    src, src_len, tgt, _ = batch
    logits, _ = model(src, src_len, tgt[:, :-1])
    loss = crit(logits.reshape(-1, logits.size(-1)), tgt[:, 1:].reshape(-1))
    loss.backward()
    return loss.item()


def main(model_name="rnn"):
    torch.set_num_threads(8)
    loaders, (sv, tv), _ = build_loaders(os.path.join(ROOT, "data"),
                                        batch_size=128, min_freq=2)
    batch = next(iter(BucketBatcher(loaders["train"][0], 128, shuffle=False)))
    crit = torch.nn.CrossEntropyLoss(ignore_index=1, label_smoothing=0.1)
    print(f"[model] {model_name}", flush=True)
    for n in [1, 4, 8, 14, 28]:
        torch.set_num_threads(n)
        model = build_model(model_name, len(sv), len(tv), **CFG[model_name])
        model.train()
        if n == 1:
            print(f"[params] {count_params(model)/1e6:.2f}M", flush=True)
        one_step(model, batch, crit)          # 预热
        ts = []
        for _ in range(3):
            t0 = time.time()
            one_step(model, batch, crit)
            ts.append(time.time() - t0)
        print(f"threads={n:2d}  单步 {min(ts):.2f} s（3 次取最快）", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "rnn")
