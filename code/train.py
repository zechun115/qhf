"""训练与解码工具。

- 训练一个 epoch，记录平均损失、耗时、梯度范数
- 验证集上计算损失与 BLEU-4（用于挑选最优 checkpoint）
- 批量贪心解码 / 束搜索解码
"""
import json
import math
import os
import time

import torch
import torch.nn as nn

from data import BucketBatcher, PAD, SOS, EOS, make_collate


def set_seed(seed=42):
    import random
    random.seed(seed)
    torch.manual_seed(seed)


def batch_decode(model, src, src_len, max_len=50, method="greedy", beam_size=3):
    """统一解码入口：greedy 或 beam search。"""
    if method == "greedy":
        return model.greedy_decode(src, src_len, max_len=max_len)
    return beam_search(model, src, src_len, beam_size=beam_size, max_len=max_len)


@torch.no_grad()
def beam_search(model, src, src_len, beam_size=3, max_len=50, len_penalty=0.7):
    """句级束搜索（RNN / Transformer 通用，逐句解码，速度较慢但质量更好）。"""
    model.eval()
    results = []
    for i in range(src.size(0)):
        s = src[i:i + 1]
        sl = src_len[i:i + 1]
        if model.name == "rnn":
            enc_out, h = model.encoder(s, sl)
            mask = model._mask(s, sl)
            hyps = [([SOS], 0.0, h, enc_out, mask)]
        else:
            mask = s.eq(PAD)
            memory = model.encoder(model._embed(model.src_emb, s), src_key_padding_mask=mask)
            hyps = [([SOS], 0.0, None, memory, mask)]
        done = []
        for _ in range(max_len):
            cand = []
            for seq, score, state, enc, m in hyps:
                y = torch.tensor([[seq[-1]]], dtype=torch.long)
                if model.name == "rnn":
                    logits, new_h, _ = model.decoder(y[:, 0], state, enc, m)
                    new_state = new_h
                else:
                    ys = torch.tensor([seq], dtype=torch.long)
                    tgt_mask = model._causal_mask(ys.size(1), ys.device)
                    hh = model.decoder(model._embed(model.tgt_emb, ys), enc,
                                       tgt_mask=tgt_mask, memory_key_padding_mask=m)
                    logits = model.out(hh[:, -1])
                    new_state = None
                logp = torch.log_softmax(logits, dim=-1)[0]
                topv, topi = logp.topk(beam_size)
                for v, t in zip(topv.tolist(), topi.tolist()):
                    cand.append((seq + [t], score + v, new_state, enc, m))
            # 长度归一化后排序
            cand.sort(key=lambda x: x[1] / ((5 + len(x[0])) / 6) ** len_penalty, reverse=True)
            hyps = []
            for c in cand:
                if c[0][-1] == EOS:
                    done.append(c)
                else:
                    hyps.append(c)
                if len(hyps) == beam_size:
                    break
            if not hyps:
                break
        pool = done if done else hyps
        best = max(pool, key=lambda x: x[1] / ((5 + len(x[0])) / 6) ** len_penalty)
        results.append([t for t in best[0][1:] if t != EOS])
    return results


def evaluate_loss(model, loader, criterion, device="cpu"):
    model.eval()
    total, ntok = 0.0, 0
    with torch.no_grad():
        for src, src_len, tgt, _ in loader:
            src, tgt = src.to(device), tgt.to(device)
            logits, _ = model(src, src_len, tgt[:, :-1])
            loss = criterion(logits.reshape(-1, logits.size(-1)), tgt[:, 1:].reshape(-1))
            n = (tgt[:, 1:] != PAD).sum().item()
            total += loss.item() * n
            ntok += n
    return total / max(ntok, 1)


def decode_dataset(model, dataset, batch_size=128, method="greedy", max_len=50, limit=None):
    """对数据集整体解码，返回 token id 列表（不含 <sos>/<eos>）。"""
    model.eval()
    collate = make_collate()
    outs = []
    n = len(dataset) if limit is None else min(limit, len(dataset))
    for i in range(0, n, batch_size):
        batch = [dataset[j] for j in range(i, min(i + batch_size, n))]
        src, src_len, _, _ = collate(batch)
        outs.extend(batch_decode(model, src, src_len, max_len=max_len, method=method))
    return outs


def train_model(model, train_ds, val_loader, vocab, cfg, out_dir):
    """训练主循环。返回 history（每轮损失/耗时/验证指标）与最优权重路径。"""
    device = cfg.get("device", "cpu")
    os.makedirs(out_dir, exist_ok=True)
    model.to(device)
    criterion = nn.CrossEntropyLoss(ignore_index=PAD, label_smoothing=cfg.get("label_smoothing", 0.1))
    opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"], betas=(0.9, 0.98), eps=1e-9)
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, mode="min", factor=0.5, patience=1)
    batcher = BucketBatcher(train_ds, cfg["batch_size"])
    warmup = cfg.get("warmup_steps", 0)      # >0 时先用线性 warmup 再交给 plateau
    base_lr = cfg["lr"]
    gstep = 0

    history = {"train_loss": [], "val_loss": [], "epoch_time": [], "grad_norm": [],
               "lr": [], "val_bleu4": []}
    best_val, best_path = float("inf"), os.path.join(out_dir, "best.pt")
    tgt_vocab = vocab[1]

    for ep in range(1, cfg["epochs"] + 1):
        model.train()
        t0, total, ntok, gnorms = time.time(), 0.0, 0, []
        for src, src_len, tgt, _ in batcher:
            src, tgt = src.to(device), tgt.to(device)
            if warmup and gstep < warmup:
                gstep += 1
                for g in opt.param_groups:
                    g["lr"] = base_lr * gstep / warmup
            else:
                gstep += 1
            opt.zero_grad()
            logits, _ = model(src, src_len, tgt[:, :-1],
                              teacher_forcing=cfg.get("teacher_forcing", 0.5))
            loss = criterion(logits.reshape(-1, logits.size(-1)), tgt[:, 1:].reshape(-1))
            loss.backward()
            gn = torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.get("clip", 1.0))
            gnorms.append(float(gn))
            opt.step()
            n = (tgt[:, 1:] != PAD).sum().item()
            total += loss.item() * n
            ntok += n
        train_loss = total / max(ntok, 1)
        val_loss = evaluate_loss(model, val_loader, criterion, device)
        sched.step(val_loss)
        ep_time = time.time() - t0

        history["train_loss"].append(train_loss)
        history["val_loss"].append(val_loss)
        history["epoch_time"].append(ep_time)
        history["grad_norm"].append(sum(gnorms) / len(gnorms))
        history["lr"].append(opt.param_groups[0]["lr"])

        msg = f"[{model.name}] ep{ep:02d} train {train_loss:.3f} val {val_loss:.3f} {ep_time:.0f}s"
        if ep % cfg.get("eval_bleu_every", 2) == 0 or ep == cfg["epochs"]:
            import sacrebleu
            preds = decode_dataset(model, val_loader.dataset, max_len=cfg.get("max_len", 50))
            hyps = [" ".join(tgt_vocab.decode(p)) for p in preds]
            refs = [" ".join(tgt_vocab.decode(d[1][1:-1])) for d in val_loader.dataset.data]
            bleu = sacrebleu.corpus_bleu(hyps, [refs]).score
            history["val_bleu4"].append(bleu)
            msg += f" valBLEU4 {bleu:.2f}"
            model.train()
        else:
            history["val_bleu4"].append(None)
        print(msg, flush=True)

        if val_loss < best_val:
            best_val = val_loss
            torch.save(model.state_dict(), best_path)
        with open(os.path.join(out_dir, "history.json"), "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=1)

    return history, best_path
