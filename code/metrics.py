"""评测指标：BLEU-1/2/4、ROUGE-L、BERTScore。

BERTScore 按作业要求统一使用 microsoft/deberta-large-mnli 作 backbone，默认参数，
取 Average F1。
"""
import sacrebleu
from rouge_score import rouge_scorer


def bleu(hyps, refs, max_n=4):
    """corpus-level BLEU，max_n 控制最高 n-gram（1/2/4）。"""
    metric = sacrebleu.BLEU(max_ngram_order=max_n, force=True)
    return metric.corpus_score(hyps, [refs]).score


def rouge_l(hyps, refs):
    scorer = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=True)
    scores = [scorer.score(r, h)["rougeL"].fmeasure for h, r in zip(hyps, refs)]
    return 100.0 * sum(scores) / len(scores)


def _patch_tokenizer_maxlen(max_len=512):
    """修复 bert_score + 新版 tokenizers 的兼容问题。

    microsoft/deberta-large-mnli 的 tokenizer 里 model_max_length 是 ~1e30，
    bert_score 会把它直接当 max_length 传给 tokenizer.encode(truncation=True)，
    新版 tokenizers 在 enable_truncation 时转成 C int 就溢出：
        OverflowError: int too big to convert while processing 'max_length'

    这里包一层 get_tokenizer，取出 tokenizer 后把 model_max_length 钳制到
    max_len。注意 bert_score/score.py 是在模块顶层 from ... import
    get_tokenizer 的，所以必须把已经 import 过的各子模块里的同名引用一并替换，
    只改 bert_score.utils 不会生效。"""
    import sys
    import bert_score.utils as bsu

    if getattr(bsu, "_maxlen_patched", False):
        return

    orig = bsu.get_tokenizer

    def patched(model_type, use_fast=False, *a, **kw):
        tok = orig(model_type, use_fast, *a, **kw)
        try:
            tok.model_max_length = min(int(tok.model_max_length), max_len)
        except Exception:
            pass
        return tok

    for name, mod in list(sys.modules.items()):
        if mod is not None and name.split(".")[0] == "bert_score" and hasattr(mod, "get_tokenizer"):
            mod.get_tokenizer = patched
    bsu._maxlen_patched = True


def bert_score_f1(hyps, refs, model_type="microsoft/deberta-large-mnli", batch_size=32):
    _patch_tokenizer_maxlen()
    from bert_score import score as bs_score
    P, R, F1 = bs_score(hyps, refs, model_type=model_type, lang="en",
                        batch_size=batch_size, verbose=True, device="cpu")
    return float(F1.mean()) * 100.0


def all_metrics(hyps, refs, with_bertscore=True, model_type="microsoft/deberta-large-mnli"):
    out = {
        "BLEU-1": bleu(hyps, refs, 1),
        "BLEU-2": bleu(hyps, refs, 2),
        "BLEU-4": bleu(hyps, refs, 4),
        "ROUGE-L": rouge_l(hyps, refs),
    }
    if with_bertscore:
        out["BERTScore-F1"] = bert_score_f1(hyps, refs, model_type=model_type)
    return out
