"""作业四主入口。

用法：
  python code/main.py data                       # 下载数据
  python code/main.py train --model rnn          # 训练 RNN Seq2Seq
  python code/main.py train --model transformer  # 训练 Transformer
  python code/main.py eval  --model rnn          # 测试集评测（含束搜索）
  python code/main.py analyze                    # 长度分组分析 + 注意力导出
  python code/main.py figures                    # 画图
"""
import argparse
import json
import os
import sys
import time

import torch

torch.set_num_threads(8)   # CPU 上 8 线程比全开更快（小模型线程开销明显）

from data import build_loaders, PAD
from models import build_model, count_params
from train import set_seed, train_model, decode_dataset, evaluate_loss

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA_DIR = os.path.join(ROOT, "data")
RES_DIR = os.path.join(ROOT, "results")
FIG_DIR = os.path.join(ROOT, "figures")

CFG = {
    "rnn": dict(emb_dim=320, hidden=320, dropout=0.3),
    "transformer": dict(d_model=256, nhead=8, num_enc=2, num_dec=2, dim_ff=512, dropout=0.1),
}
TRAIN_CFG = {
    "rnn": dict(epochs=10, batch_size=128, lr=1.5e-3, teacher_forcing=0.5,
                label_smoothing=0.1, clip=1.0, max_len=50, eval_bleu_every=2),
    # Transformer 按原论文惯例加线性 warmup：不加时首轮损失会冲到 17 以上（明显不稳定）
    "transformer": dict(epochs=10, batch_size=128, lr=5e-4, warmup_steps=300,
                        label_smoothing=0.1, clip=1.0, max_len=50, eval_bleu_every=2),
}


def get_data():
    loaders, vocabs, pairs = build_loaders(DATA_DIR, batch_size=128, min_freq=2)
    return loaders, vocabs, pairs


def cmd_train(args):
    set_seed(42)
    loaders, (src_vocab, tgt_vocab), pairs = get_data()
    print(f"[vocab] en={len(src_vocab)} de={len(tgt_vocab)}；"
          f"train={len(pairs['train'])} val={len(pairs['val'])} test={len(pairs['test'])}")
    model = build_model(args.model, len(src_vocab), len(tgt_vocab), **CFG[args.model])
    print(f"[model] {args.model} 参数量 {count_params(model)/1e6:.2f}M")
    cfg = dict(TRAIN_CFG[args.model])
    if args.epochs:
        cfg["epochs"] = args.epochs
    out_dir = os.path.join(RES_DIR, args.model)
    t0 = time.time()
    history, best = train_model(model, loaders["train"][0], loaders["val"],
                                (src_vocab, tgt_vocab), cfg, out_dir)
    total = time.time() - t0
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump({"model": args.model, "params": count_params(model),
                   "total_train_seconds": total, "cfg": cfg, "history": history},
                  f, ensure_ascii=False, indent=1)
    print(f"[done] {args.model} 训练总耗时 {total/60:.1f} 分钟，最优权重 {best}")


def load_trained(model_name, vocabs):
    model = build_model(model_name, len(vocabs[0]), len(vocabs[1]), **CFG[model_name])
    path = os.path.join(RES_DIR, model_name, "best.pt")
    model.load_state_dict(torch.load(path, map_location="cpu"))
    model.eval()
    return model


def cmd_eval(args):
    from metrics import all_metrics
    set_seed(42)
    loaders, vocabs, pairs = get_data()
    tgt_vocab = vocabs[1]
    model = load_trained(args.model, vocabs)
    ds = loaders["test"].dataset
    # 参考译文用原始目标文本（而不是从词表 id 反解），否则 OOV 词会变成 <unk>，
    # 让 BLEU 在“有损参考”上计算，还会奖励模型输出的 <unk>。
    refs = [" ".join(p[1]) for p in pairs["test"]]
    srcs = [" ".join(p[0]) for p in pairs["test"]]

    out = {"srcs": srcs, "refs": refs}
    metrics = {}
    for method in (["greedy"] if args.no_beam else ["greedy", "beam"]):
        t0 = time.time()
        preds = decode_dataset(model, ds, method=method)
        hyps = [" ".join(tgt_vocab.decode(p)) for p in preds]
        sec = time.time() - t0
        out[f"hyps_{method}"] = hyps
        m = all_metrics(hyps, refs,
                        with_bertscore=(not args.no_bertscore) and method == "greedy",
                        model_type=args.bert_model)
        m["decode_seconds"] = sec
        metrics[method] = m
        print(f"[{args.model}/{method}] " + " ".join(f"{k}={v:.2f}" for k, v in m.items()))

    d = os.path.join(RES_DIR, args.model)
    # 挑三条示例：最好 / 中等 / 失败（句级 BLEU），供报告表格使用
    if "hyps_greedy" in out and args.model == "rnn":
        import sacrebleu as sb
        scores = [sb.sentence_bleu(h, [r]).score
                  for h, r in zip(out["hyps_greedy"], refs)]
        order = sorted(range(len(scores)), key=lambda i: scores[i])
        pick = [order[len(order) // 2], order[-3], order[0]]
        out["example_idx"] = pick
        print("[examples] 索引", pick, [round(scores[i], 1) for i in pick])

    with open(os.path.join(d, "predictions.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(os.path.join(d, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=1)


def cmd_analyze(args):
    """按源句长度分组统计 BLEU，并导出 RNN 注意力矩阵用于可视化。"""
    import sacrebleu
    loaders, vocabs, pairs = get_data()
    tgt_vocab = vocabs[1]
    summary = {}
    for model_name in ["rnn", "transformer"]:
        pred_path = os.path.join(RES_DIR, model_name, "predictions.json")
        if not os.path.exists(pred_path):
            continue
        with open(pred_path, encoding="utf-8") as f:
            pred = json.load(f)
        refs, hyps = pred["refs"], pred["hyps_greedy"]
        lens = [len(s.split()) for s in pred["srcs"]]
        buckets = [(0, 8), (9, 12), (13, 16), (17, 20), (21, 99)]
        rows = []
        for lo, hi in buckets:
            idx = [i for i, l in enumerate(lens) if lo <= l <= hi]
            if len(idx) < 5:
                continue
            b = sacrebleu.corpus_bleu([hyps[i] for i in idx], [[refs[i] for i in idx]]).score
            rows.append({"range": f"{lo}-{hi}" if hi < 99 else f"{lo}+",
                         "n": len(idx), "bleu4": b})
        summary[model_name] = rows
    with open(os.path.join(RES_DIR, "length_bleu.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print("[analyze] 长度分组统计完成")

    # 注意力矩阵：挑一条测试句，用 RNN 解码，导出 attn
    if os.path.exists(os.path.join(RES_DIR, "rnn", "best.pt")):
        model = load_trained("rnn", vocabs)
        ds = loaders["test"].dataset
        idx = args.attn_index
        batch = [ds[idx]]
        from data import make_collate
        src, src_len, _, _ = make_collate()(batch)
        with torch.no_grad():
            outs, attn, _, _ = model.greedy_decode(src, src_len, max_len=50, return_attn=True)
        src_tokens = pairs["test"][idx][0]
        hyp_tokens = tgt_vocab.decode(outs[0])
        import numpy as np
        np.savez(os.path.join(RES_DIR, "attn_rnn.npz"),
                 attn=attn[0, :len(hyp_tokens)].detach().numpy(),
                 src=src_tokens, hyp=hyp_tokens)
        print("[analyze] 注意力矩阵已导出", len(src_tokens), "x", len(hyp_tokens))


def cmd_figures(args):
    import visualize
    visualize.main(RES_DIR, FIG_DIR)
    print("[figures] 已输出到", FIG_DIR)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("data"); s.set_defaults(func=lambda a: get_data())

    s = sub.add_parser("train")
    s.add_argument("--model", choices=["rnn", "transformer"], required=True)
    s.add_argument("--epochs", type=int, default=None)
    s.set_defaults(func=cmd_train)

    s = sub.add_parser("eval")
    s.add_argument("--model", choices=["rnn", "transformer"], required=True)
    s.add_argument("--no-beam", action="store_true")
    s.add_argument("--no-bertscore", action="store_true")
    s.add_argument("--bert-model", default="microsoft/deberta-large-mnli")
    s.set_defaults(func=cmd_eval)

    s = sub.add_parser("analyze")
    s.add_argument("--attn-index", type=int, default=17)
    s.set_defaults(func=cmd_analyze)

    s = sub.add_parser("figures"); s.set_defaults(func=cmd_figures)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
