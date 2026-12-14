"""两个 Seq2Seq 模型：GRU + Luong Attention，以及 nn.Transformer 版本。

两者词表、embedding 维度、参数规模尽量对齐，便于公平比较。
"""
import math

import torch
import torch.nn as nn

from data import PAD, SOS, EOS


# ---------------------------------------------------------------- RNN Seq2Seq
class EncoderGRU(nn.Module):
    def __init__(self, vocab_size, emb_dim=256, hidden=512, dropout=0.3):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, emb_dim, padding_idx=PAD)
        self.drop = nn.Dropout(dropout)
        self.rnn = nn.GRU(emb_dim, hidden, num_layers=1, batch_first=True)

    def forward(self, src, src_len):
        emb = self.drop(self.emb(src))
        packed = nn.utils.rnn.pack_padded_sequence(
            emb, src_len.cpu(), batch_first=True, enforce_sorted=False)
        out, hidden = self.rnn(packed)
        out, _ = nn.utils.rnn.pad_packed_sequence(
            out, batch_first=True, total_length=src.size(1))
        return out, hidden.squeeze(0)          # (B,L,H), (B,H)


class LuongAttention(nn.Module):
    """general 打分：score = h_t^T W h_s。"""

    def __init__(self, hidden):
        super().__init__()
        self.W = nn.Linear(hidden, hidden, bias=False)

    def forward(self, dec_h, enc_out, src_mask):
        # dec_h: (B,H) -> (B,1,H)；enc_out: (B,L,H)
        score = torch.bmm(self.W(enc_out), dec_h.unsqueeze(2)).squeeze(2)  # (B,L)
        score = score.masked_fill(~src_mask, -1e9)
        attn = torch.softmax(score, dim=1)
        ctx = torch.bmm(attn.unsqueeze(1), enc_out).squeeze(1)             # (B,H)
        return ctx, attn


class DecoderGRU(nn.Module):
    def __init__(self, vocab_size, emb_dim=256, hidden=512, dropout=0.3, tie_emb=None):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, emb_dim, padding_idx=PAD)
        self.drop = nn.Dropout(dropout)
        self.attn = LuongAttention(hidden)
        self.rnn = nn.GRU(emb_dim + hidden, hidden, num_layers=1, batch_first=True)
        # 先把 [h_t; c_t] 压回 emb_dim，再与目标端词嵌入共享权重输出词表分布
        self.proj = nn.Linear(hidden * 2, emb_dim)
        self.out = nn.Linear(emb_dim, vocab_size)
        self.vocab_size = vocab_size
        if tie_emb:                       # 输出层与词嵌入共享权重，压缩参数量
            self.out.weight = self.emb.weight

    def forward(self, y_in, hidden, enc_out, src_mask):
        emb = self.drop(self.emb(y_in))
        ctx, attn = self.attn(hidden, enc_out, src_mask)
        out, hidden = self.rnn(torch.cat([emb, ctx], dim=-1).unsqueeze(1), hidden.unsqueeze(0))
        out = out.squeeze(1)
        logits = self.out(torch.tanh(self.proj(torch.cat([out, ctx], dim=-1))))
        return logits, hidden.squeeze(0), attn


class Seq2SeqGRU(nn.Module):
    def __init__(self, src_vocab, tgt_vocab, emb_dim=256, hidden=512, dropout=0.3):
        super().__init__()
        self.encoder = EncoderGRU(src_vocab, emb_dim, hidden, dropout)
        self.decoder = DecoderGRU(tgt_vocab, emb_dim, hidden, dropout, tie_emb=True)
        self.hidden = hidden
        self.name = "rnn"

    @staticmethod
    def _mask(src, src_len):
        idx = torch.arange(src.size(1), device=src.device)[None, :]
        return idx < src_len.to(src.device)[:, None]

    def forward(self, src, src_len, tgt_in, teacher_forcing=0.5):
        enc_out, h = self.encoder(src, src_len)
        mask = self._mask(src, src_len)
        B, T = tgt_in.shape
        logits = torch.zeros(B, T, self.decoder.out.out_features, device=src.device)
        attns = torch.zeros(B, T, enc_out.size(1), device=src.device)
        y_in = tgt_in[:, 0]
        for t in range(T):
            out, h, attn = self.decoder(y_in, h, enc_out, mask)
            logits[:, t] = out
            attns[:, t] = attn
            if t + 1 < T:
                use_tf = torch.rand(1).item() < teacher_forcing
                y_in = tgt_in[:, t + 1] if use_tf else out.argmax(-1)
        return logits, attns

    @torch.no_grad()
    def greedy_decode(self, src, src_len, max_len=50, return_attn=False):
        self.eval()
        enc_out, h = self.encoder(src, src_len)
        mask = self._mask(src, src_len)
        B = src.size(0)
        y = torch.full((B,), SOS, dtype=torch.long, device=src.device)
        outs = [[] for _ in range(B)]
        done = torch.zeros(B, dtype=torch.bool, device=src.device)
        attn_hist = []
        for _ in range(max_len):
            logits, h, attn = self.decoder(y, h, enc_out, mask)
            if return_attn:
                attn_hist.append(attn)
            y = logits.argmax(-1)
            for i in range(B):
                if not done[i]:
                    if y[i].item() == EOS:
                        done[i] = True
                    else:
                        outs[i].append(y[i].item())
            if bool(done.all()):
                break
        if return_attn:
            return outs, torch.stack(attn_hist, 1), enc_out, mask
        return outs


# ---------------------------------------------------------- Transformer Seq2Seq
class PositionalEncoding(nn.Module):
    def __init__(self, d_model, max_len=200, dropout=0.1):
        super().__init__()
        pe = torch.zeros(max_len, d_model)
        pos = torch.arange(0, max_len).unsqueeze(1).float()
        div = torch.exp(torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model))
        pe[:, 0::2] = torch.sin(pos * div)
        pe[:, 1::2] = torch.cos(pos * div)
        self.register_buffer("pe", pe.unsqueeze(0))
        self.drop = nn.Dropout(dropout)

    def forward(self, x):
        return self.drop(x + self.pe[:, :x.size(1)])


class Seq2SeqTransformer(nn.Module):
    def __init__(self, src_vocab, tgt_vocab, d_model=256, nhead=8,
                 num_enc=2, num_dec=2, dim_ff=1024, dropout=0.1):
        super().__init__()
        self.d_model = d_model
        self.src_emb = nn.Embedding(src_vocab, d_model, padding_idx=PAD)
        self.tgt_emb = nn.Embedding(tgt_vocab, d_model, padding_idx=PAD)
        self.pos = PositionalEncoding(d_model, dropout=dropout)
        enc_layer = nn.TransformerEncoderLayer(d_model, nhead, dim_ff, dropout,
                                               batch_first=True, norm_first=False)
        dec_layer = nn.TransformerDecoderLayer(d_model, nhead, dim_ff, dropout,
                                               batch_first=True, norm_first=False)
        self.encoder = nn.TransformerEncoder(enc_layer, num_enc)
        self.decoder = nn.TransformerDecoder(dec_layer, num_dec)
        self.out = nn.Linear(d_model, tgt_vocab)
        self.out.weight = self.tgt_emb.weight     # 输出与目标端嵌入共享
        self.name = "transformer"
        self._init_embeddings()

    def _init_embeddings(self):
        """按原论文用 xavier_uniform 初始化嵌入（与输出层共享同一矩阵）。

        nn.Embedding 默认是 N(0,1)，而 _embed 之后还要乘 sqrt(d_model)，
        初始激活的标准差会到 16 左右，初始交叉熵能到 40 以上、训练直接发散。
        """
        for emb in (self.src_emb, self.tgt_emb):
            nn.init.xavier_uniform_(emb.weight)
            with torch.no_grad():
                emb.weight[PAD].zero_()

    @staticmethod
    def _causal_mask(sz, device):
        return torch.triu(torch.full((sz, sz), float("-inf"), device=device), diagonal=1)

    def _embed(self, emb, x):
        return self.pos(emb(x) * math.sqrt(self.d_model))

    def forward(self, src, src_len, tgt_in, teacher_forcing=None):
        src_mask = src.eq(PAD)
        tgt_mask = self._causal_mask(tgt_in.size(1), src.device)
        memory = self.encoder(self._embed(self.src_emb, src), src_key_padding_mask=src_mask)
        h = self.decoder(self._embed(self.tgt_emb, tgt_in), memory,
                         tgt_mask=tgt_mask, tgt_key_padding_mask=tgt_in.eq(PAD),
                         memory_key_padding_mask=src_mask)
        return self.out(h), None

    @torch.no_grad()
    def greedy_decode(self, src, src_len, max_len=50, return_attn=False):
        self.eval()
        B = src.size(0)
        src_mask = src.eq(PAD)
        memory = self.encoder(self._embed(self.src_emb, src), src_key_padding_mask=src_mask)
        ys = torch.full((B, 1), SOS, dtype=torch.long, device=src.device)
        done = torch.zeros(B, dtype=torch.bool, device=src.device)
        outs = [[] for _ in range(B)]
        attn_hist = []
        for _ in range(max_len):
            tgt_mask = self._causal_mask(ys.size(1), src.device)
            h = self.decoder(self._embed(self.tgt_emb, ys), memory, tgt_mask=tgt_mask,
                             memory_key_padding_mask=src_mask)
            logits = self.out(h[:, -1])
            if return_attn:
                attn_hist.append(h[:, -1])
            nxt = logits.argmax(-1)
            ys = torch.cat([ys, nxt.unsqueeze(1)], dim=1)
            for i in range(B):
                if not done[i]:
                    if nxt[i].item() == EOS:
                        done[i] = True
                    else:
                        outs[i].append(nxt[i].item())
            if bool(done.all()):
                break
        if return_attn:
            return outs, None, memory, src_mask
        return outs


def build_model(kind, src_vocab, tgt_vocab, **kw):
    if kind == "rnn":
        return Seq2SeqGRU(src_vocab, tgt_vocab, **kw)
    if kind == "transformer":
        return Seq2SeqTransformer(src_vocab, tgt_vocab, **kw)
    raise ValueError(kind)


def count_params(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)
