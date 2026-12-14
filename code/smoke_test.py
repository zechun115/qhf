"""冒烟测试：用极小数据走通 训练-解码-评测-分析-画图 全链路（不写正式结果）。"""
import json
import os
import sys
import tempfile

import torch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "code"))
torch.set_num_threads(2)

from data import build_loaders, TranslationDataset, make_collate
from models import build_model, count_params
from train import train_model, decode_dataset
from metrics import bleu, rouge_l

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
tmp = tempfile.mkdtemp(prefix="smoke_")
print("临时目录", tmp)

loaders, (sv, tv), pairs = build_loaders(DATA)
print("vocab", len(sv), len(tv))

sub = TranslationDataset(pairs["train"][:400], sv, tv)
val_ds = TranslationDataset(pairs["val"][:64], sv, tv)
val_loader = torch.utils.data.DataLoader(val_ds, batch_size=32, collate_fn=make_collate())

for name, kw in [("rnn", dict(emb_dim=64, hidden=64, dropout=0.1)),
                 ("transformer", dict(d_model=64, nhead=4, num_enc=1, num_dec=1, dim_ff=128, dropout=0.1))]:
    m = build_model(name, len(sv), len(tv), **kw)
    print(f"[{name}] {count_params(m)/1e6:.2f}M")
    cfg = dict(epochs=1, batch_size=32, lr=1e-3, teacher_forcing=0.5,
               label_smoothing=0.1, clip=1.0, max_len=20, eval_bleu_every=1)
    hist, best = train_model(m, sub, val_loader, (sv, tv), cfg, os.path.join(tmp, name))
    m.load_state_dict(torch.load(best))
    ids = decode_dataset(m, val_ds, batch_size=8, method="greedy", max_len=15)
    hyps = [" ".join(tv.decode(i)) for i in ids]
    refs = [" ".join(tv.decode(d[1][1:-1])) for d in val_ds.data]
    ids_b = decode_dataset(m, val_ds, batch_size=8, method="beam", max_len=15)
    hyps_b = [" ".join(tv.decode(i)) for i in ids_b]
    print(f"  greedy BLEU1 {bleu(hyps, refs,1):.1f} BLEU4 {bleu(hyps, refs,4):.1f} ROUGE-L {rouge_l(hyps,refs):.1f}")
    print(f"  beam   BLEU4 {bleu(hyps_b, refs,4):.1f}")
    print("  示例:", hyps[0][:60], "|", refs[0][:60])
print("SMOKE_OK")
