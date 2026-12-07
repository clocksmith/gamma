#!/usr/bin/env python3
"""Train compute-matched small causal Transformer LMs across frozen BITS vocabularies and evaluate lossless BPB + Python completion."""
import argparse
import ast
from difflib import SequenceMatcher
import json
import math
from pathlib import Path
import random
import statistics
import sys
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prepare_tokens as pt  # noqa: E402

HELD_OUT_SUITES = [
    'codenet-fresh',
    'codenet-fresh2',
    'project-express',
    'project-python',
    'project-javascript',
    'catalogue-test',
]


class TransformerBlock(nn.Module):
    def __init__(self, d_model: int, n_head: int, d_ff: int):
        super().__init__()
        self.ln1 = nn.LayerNorm(d_model)
        self.attn = nn.MultiheadAttention(d_model, n_head, batch_first=True)
        self.ln2 = nn.LayerNorm(d_model)
        self.mlp = nn.Sequential(
            nn.Linear(d_model, d_ff),
            nn.GELU(),
            nn.Linear(d_ff, d_model),
        )

    def forward(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        h = self.ln1(x)
        attn_out, _ = self.attn(h, h, h, attn_mask=mask, need_weights=False, is_causal=True)
        x = x + attn_out
        return x + self.mlp(self.ln2(x))


class TinyCodeLM(nn.Module):
    def __init__(self, vocab_size: int, seq_len: int = 256, d_model: int = 192, n_layer: int = 4, n_head: int = 4, d_ff: int = 768):
        super().__init__()
        self.vocab_size = vocab_size
        self.seq_len = seq_len
        self.tok_emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(seq_len, d_model)
        self.blocks = nn.ModuleList([TransformerBlock(d_model, n_head, d_ff) for _ in range(n_layer)])
        self.ln_f = nn.LayerNorm(d_model)
        self.head = nn.Linear(d_model, vocab_size, bias=False)
        self.head.weight = self.tok_emb.weight
        self.apply(self._init_weights)

    @staticmethod
    def _init_weights(module):
        if isinstance(module, (nn.Linear, nn.Embedding)):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if isinstance(module, nn.Linear) and module.bias is not None:
                nn.init.zeros_(module.bias)

    def forward(self, idx: torch.Tensor) -> torch.Tensor:
        _, t = idx.shape
        pos = torch.arange(t, device=idx.device)
        x = self.tok_emb(idx) + self.pos_emb(pos)
        mask = torch.triu(torch.full((t, t), float('-inf'), device=idx.device), diagonal=1)
        for blk in self.blocks:
            x = blk(x, mask)
        return self.head(self.ln_f(x))


def sync_device(device: torch.device):
    if device.type == 'mps':
        torch.mps.synchronize()
    elif device.type == 'cuda':
        torch.cuda.synchronize()


def sample_batch(stream: torch.Tensor, batch_size: int, seq_len: int, rng: np.random.Generator, device: torch.device):
    max_start = len(stream) - seq_len - 1
    starts = rng.integers(0, max_start, size=batch_size)
    offsets = np.arange(seq_len + 1)
    seqs = stream[starts[:, None] + offsets[None, :]].to(device=device, dtype=torch.long)
    return seqs[:, :-1], seqs[:, 1:]


@torch.no_grad()
def evaluate_suite_lossless(
    model: TinyCodeLM,
    vocab: pt.FastVocab,
    files: list[tuple[str, bytes]],
    device: torch.device,
    seq_len: int = 256,
    batch_size: int = 32,
) -> dict:
    """Evaluate exact lossless bits per byte across files, scoring every token including EOF once."""
    model.eval()
    stride = seq_len // 2
    windows = []  # (x_list, target_list, valid_start_pos)
    total_raw_bytes = 0
    total_tokens_no_eof = 0
    total_tokens_with_eof = 0
    total_esc = 0

    for _, raw in files:
        total_raw_bytes += len(raw)
        syms = vocab.encode_bytes(raw).tolist()
        total_tokens_no_eof += len(syms)
        total_esc += sum(1 for s in syms if s == vocab.ESC)
        full = syms + [vocab.EOF]
        total_tokens_with_eof += len(full)

        # Predict full[t] given [EOF] + full[:t].
        stream = [vocab.EOF] + full
        n_tgt = len(full)
        pos = 0
        while pos < n_tgt:
            if pos == 0:
                end = min(seq_len, n_tgt)
                x = stream[0:end]
                y = stream[1:end + 1]
                score_from = 0
                pos = end
            else:
                ctx_start = max(0, pos - stride)
                end = min(ctx_start + seq_len, n_tgt)
                x = stream[ctx_start:end]
                y = stream[ctx_start + 1:end + 1]
                score_from = pos - ctx_start
                pos = end
            windows.append((x, y, score_from))

    total_nll_nats = 0.0
    scored_tokens = 0
    # Bucket by length for clean batching without padding distortion.
    by_len: dict[int, list] = {}
    for w in windows:
        by_len.setdefault(len(w[0]), []).append(w)

    for wlen, group in by_len.items():
        for i in range(0, len(group), batch_size):
            chunk = group[i:i + batch_size]
            xb = torch.tensor([c[0] for c in chunk], dtype=torch.long, device=device)
            yb = torch.tensor([c[1] for c in chunk], dtype=torch.long, device=device)
            logits = model(xb)
            losses = F.cross_entropy(logits.reshape(-1, model.vocab_size), yb.reshape(-1), reduction='none').reshape(len(chunk), wlen)
            for row_idx, (_, _, s_from) in enumerate(chunk):
                row_loss = losses[row_idx, s_from:].sum().item()
                total_nll_nats += row_loss
                scored_tokens += (wlen - s_from)

    assert scored_tokens == total_tokens_with_eof, f'Token accounting mismatch: {scored_tokens} vs {total_tokens_with_eof}'
    nll_bits = total_nll_nats / math.log(2.0)
    esc_bits = 8.0 * total_esc
    total_bits = nll_bits + esc_bits
    return {
        'raw_bytes': total_raw_bytes,
        'tokens_no_eof': total_tokens_no_eof,
        'tokens_with_eof': total_tokens_with_eof,
        'esc_count': total_esc,
        'esc_rate': round(total_esc / max(1, total_tokens_no_eof), 6),
        'tokens_per_byte': round(total_tokens_no_eof / max(1, total_raw_bytes), 6),
        'nll_bits_per_token': round(nll_bits / max(1, scored_tokens), 6),
        'lossless_bpb': round(total_bits / max(1, total_raw_bytes), 6),
        'lm_only_bpb': round(nll_bits / max(1, total_raw_bytes), 6),
    }


def extract_python_prompt(raw: bytes) -> tuple[str, str, str] | None:
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        return None
    lines = text.splitlines(keepends=True)
    for idx in range(len(lines) - 1, -1, -1):
        stripped = lines[idx].strip()
        if not stripped or stripped.startswith('#'):
            continue
        if len(stripped) < 4:
            continue
        prefix = ''.join(lines[:idx])
        if len(prefix.encode('utf-8')) < 128:
            continue
        target = lines[idx].rstrip('\r\n')
        suffix = ''.join(lines[idx + 1:])
        return prefix, target, suffix
    return None


def build_completion_prompts(corpora: dict, max_per_source: int = 100) -> list[dict]:
    prompts = []
    for source_name in ('codenet-fresh', 'project-python'):
        added = 0
        for fname, raw in corpora[source_name]:
            if source_name == 'codenet-fresh' and not fname.endswith('.py'):
                continue
            if source_name == 'project-python' and not fname.endswith('.py'):
                continue
            ext = extract_python_prompt(raw)
            if ext is None:
                continue
            prefix, target, suffix = ext
            prompts.append({
                'source': source_name,
                'file': fname,
                'prefix': prefix,
                'target': target,
                'suffix': suffix,
            })
            added += 1
            if added >= max_per_source:
                break
    return prompts


@torch.no_grad()
def evaluate_python_completion(
    model: TinyCodeLM,
    vocab: pt.FastVocab,
    prompts: list[dict],
    device: torch.device,
    seq_len: int = 256,
    max_new_tokens: int = 48,
    max_new_bytes: int = 96,
) -> dict:
    model.eval()
    exact_matches = 0
    ast_valid = 0
    sims = []
    total_gen_tokens = 0
    total_gen_bytes = 0
    total_esc_gen = 0

    sync_device(device)
    t0 = time.perf_counter()

    for item in prompts:
        prefix_bytes = item['prefix'].encode('utf-8')
        ctx = [vocab.EOF] + vocab.encode_bytes(prefix_bytes).tolist()
        if len(ctx) > seq_len - 1:
            ctx = ctx[-(seq_len - 1):]
        cur = list(ctx)
        gen_bytes = bytearray()

        for _ in range(max_new_tokens):
            inp = torch.tensor([cur[-seq_len:]], dtype=torch.long, device=device)
            logits = model(inp)
            nxt = int(logits[0, -1].argmax().item())
            total_gen_tokens += 1
            if nxt == vocab.EOF:
                break
            cur.append(nxt)
            if nxt == vocab.ESC:
                gen_bytes.extend(b'?')
                total_esc_gen += 1
            else:
                gen_bytes.extend(vocab.entries[nxt])
            if b'\n' in gen_bytes or len(gen_bytes) >= max_new_bytes:
                break

        raw_line = bytes(gen_bytes).split(b'\n', 1)[0][:max_new_bytes]
        total_gen_bytes += len(raw_line)
        pred_line = raw_line.decode('utf-8', errors='replace')
        pred_strip = pred_line.strip()
        tgt_strip = item['target'].strip()
        if pred_strip == tgt_strip:
            exact_matches += 1
        sims.append(SequenceMatcher(None, pred_strip, tgt_strip).ratio())
        try:
            ast.parse(item['prefix'] + pred_line + '\n' + item['suffix'])
            ast_valid += 1
        except SyntaxError:
            pass

    sync_device(device)
    elapsed = max(1e-6, time.perf_counter() - t0)
    n = max(1, len(prompts))
    return {
        'prompts': len(prompts),
        'exact_match_rate': round(exact_matches / n, 4),
        'ast_valid_rate': round(ast_valid / n, 4),
        'mean_similarity': round(statistics.mean(sims) if sims else 0.0, 4),
        'gen_tokens': total_gen_tokens,
        'gen_bytes': total_gen_bytes,
        'gen_esc_tokens': total_esc_gen,
        'elapsed_s': round(elapsed, 3),
        'tokens_per_sec': round(total_gen_tokens / elapsed, 1),
        'bytes_per_sec': round(total_gen_bytes / elapsed, 1),
    }


def resolve_device(requested: str) -> torch.device:
    if requested == 'cpu':
        return torch.device('cpu')
    if requested == 'mps':
        if not torch.backends.mps.is_available():
            raise RuntimeError('MPS requested but torch.backends.mps.is_available() is False')
        return torch.device('mps')
    if requested == 'cuda':
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA requested but unavailable')
        return torch.device('cuda')
    if torch.backends.mps.is_available():
        return torch.device('mps')
    if torch.cuda.is_available():
        return torch.device('cuda')
    return torch.device('cpu')


def run_single(
    arm: str,
    seed: int,
    corpora: dict,
    prompts: list[dict],
    device: torch.device,
    wall_budget_s: float,
    eq_step: int,
    seq_len: int,
    d_model: int,
    n_layer: int,
    n_head: int,
    d_ff: int,
    batch_size: int,
    max_steps: int,
) -> dict:
    torch.manual_seed(seed)
    np_rng = np.random.default_rng(seed)
    random.seed(seed)

    entries = pt.load_arm_entries(arm)
    vocab = pt.FastVocab(arm, entries)
    train_arr = np.load(HERE / 'out' / 'cache' / arm / 'catalogue-train.npy')
    train_stream = torch.from_numpy(train_arr.astype(np.int64))
    parity_path = HERE / 'out' / 'token_parity.json'
    train_tpb = json.loads(parity_path.read_text())['arms'][arm]['suites']['catalogue-train']['tokens_per_byte'] if parity_path.exists() else None

    lr_max = 1e-3
    lr_min = 1e-4
    warmup_steps = 30

    def lr_for(step_idx: int, elapsed_s: float) -> float:
        if step_idx < warmup_steps:
            return lr_max * float(step_idx + 1) / float(warmup_steps)
        frac = min(1.0, max(0.0, elapsed_s / wall_budget_s)) if wall_budget_s > 0 else 1.0
        return lr_min + 0.5 * (lr_max - lr_min) * (1.0 + math.cos(math.pi * frac))

    model = TinyCodeLM(
        vocab_size=vocab.vocab_size,
        seq_len=seq_len,
        d_model=d_model,
        n_layer=n_layer,
        n_head=n_head,
        d_ff=d_ff,
    ).to(device)
    n_params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=lr_max, weight_decay=0.01)

    # Warm up graph compilation outside wall_budget_s.
    wx, wy = sample_batch(train_stream, min(4, batch_size), seq_len, np_rng, device)
    loss = F.cross_entropy(model(wx).reshape(-1, vocab.vocab_size), wy.reshape(-1))
    opt.zero_grad()
    loss.backward()
    opt.step()
    sync_device(device)

    # Reset model & optimizer for clean reproducible timing.
    torch.manual_seed(seed)
    np_rng = np.random.default_rng(seed)
    model = TinyCodeLM(
        vocab_size=vocab.vocab_size,
        seq_len=seq_len,
        d_model=d_model,
        n_layer=n_layer,
        n_head=n_head,
        d_ff=d_ff,
    ).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr_max, weight_decay=0.01)

    eq_step_suites = None
    steps = 0
    tokens_seen = 0
    last_loss = None

    sync_device(device)
    t_start = time.perf_counter()

    while steps < max_steps:
        elapsed_now = time.perf_counter() - t_start
        if wall_budget_s > 0 and elapsed_now >= wall_budget_s:
            break
        cur_lr = lr_for(steps, elapsed_now)
        for pg in opt.param_groups:
            pg['lr'] = cur_lr
        model.train()
        xb, yb = sample_batch(train_stream, batch_size, seq_len, np_rng, device)
        logits = model(xb)
        loss = F.cross_entropy(logits.reshape(-1, vocab.vocab_size), yb.reshape(-1))
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        sync_device(device)

        steps += 1
        tokens_seen += batch_size * seq_len
        last_loss = float(loss.item())
        if math.isnan(last_loss):
            raise FloatingPointError(f'NaN loss encountered on {arm} seed={seed} step={steps}')

        if eq_step > 0 and steps == eq_step:
            sync_device(device)
            eval_t0 = time.perf_counter()
            eq_step_suites = {
                s: evaluate_suite_lossless(model, vocab, corpora[s], device, seq_len=seq_len, batch_size=batch_size)
                for s in HELD_OUT_SUITES
            }
            sync_device(device)
            t_start += (time.perf_counter() - eval_t0)

    elapsed_train_s = time.perf_counter() - t_start

    final_suites = {
        s: evaluate_suite_lossless(model, vocab, corpora[s], device, seq_len=seq_len, batch_size=batch_size)
        for s in HELD_OUT_SUITES
    }
    completion = evaluate_python_completion(model, vocab, prompts, device, seq_len=seq_len)

    return {
        'arm': arm,
        'seed': seed,
        'device': str(device),
        'vocab_size': vocab.vocab_size,
        'params': n_params,
        'seq_len': seq_len,
        'd_model': d_model,
        'n_layer': n_layer,
        'n_head': n_head,
        'batch_size': batch_size,
        'wall_budget_s': wall_budget_s,
        'train_wall_s': round(elapsed_train_s, 3),
        'steps': steps,
        'tokens_seen': tokens_seen,
        'raw_bytes_seen_est': round(tokens_seen / train_tpb) if train_tpb else None,
        'final_train_loss': round(last_loss, 4) if last_loss is not None else None,
        'final_suites': final_suites,
        'eq_step': eq_step if eq_step_suites is not None else None,
        'eq_step_suites': eq_step_suites,
        'completion': completion,
    }


def summarize_and_write(runs: list[dict], arms: list[str]):
    by_arm: dict[str, list[dict]] = {a: [] for a in arms}
    for r in runs:
        by_arm.setdefault(r['arm'], []).append(r)

    summary = {'arms': {}, 'reversal_bpb_deltas': {}, 'equal_step_bpb_deltas': {}}
    for arm, arm_runs in by_arm.items():
        if not arm_runs:
            continue
        suites_agg = {}
        eq_suites_agg = {}
        eq_runs = [r for r in arm_runs if r.get('eq_step_suites')]
        for s in HELD_OUT_SUITES:
            bpbs = [r['final_suites'][s]['lossless_bpb'] for r in arm_runs]
            tpbs = [r['final_suites'][s]['tokens_per_byte'] for r in arm_runs]
            suites_agg[s] = {
                'lossless_bpb_mean': round(statistics.mean(bpbs), 5),
                'lossless_bpb_spread': round((max(bpbs) - min(bpbs)) / 2.0, 5),
                'tokens_per_byte': tpbs[0],
            }
            if len(eq_runs) == len(arm_runs):
                eb = [r['eq_step_suites'][s]['lossless_bpb'] for r in eq_runs]
                eq_suites_agg[s] = {
                    'lossless_bpb_mean': round(statistics.mean(eb), 5),
                    'lossless_bpb_spread': round((max(eb) - min(eb)) / 2.0, 5),
                }
        comp_exact = [r['completion']['exact_match_rate'] for r in arm_runs]
        comp_ast = [r['completion']['ast_valid_rate'] for r in arm_runs]
        comp_sim = [r['completion']['mean_similarity'] for r in arm_runs]
        comp_bps = [r['completion']['bytes_per_sec'] for r in arm_runs]
        raw_est = [r['raw_bytes_seen_est'] for r in arm_runs if r.get('raw_bytes_seen_est') is not None]
        summary['arms'][arm] = {
            'runs': len(arm_runs),
            'params': arm_runs[0]['params'],
            'mean_steps': round(statistics.mean(r['steps'] for r in arm_runs), 1),
            'mean_tokens_seen': round(statistics.mean(r['tokens_seen'] for r in arm_runs)),
            'mean_raw_bytes_seen_est': round(statistics.mean(raw_est)) if raw_est else None,
            'suites': suites_agg,
            'eq_step': eq_runs[0]['eq_step'] if len(eq_runs) == len(arm_runs) else None,
            'eq_step_suites': eq_suites_agg if eq_suites_agg else None,
            'completion': {
                'exact_match_mean': round(statistics.mean(comp_exact), 4),
                'ast_valid_mean': round(statistics.mean(comp_ast), 4),
                'similarity_mean': round(statistics.mean(comp_sim), 4),
                'bytes_per_sec_mean': round(statistics.mean(comp_bps), 1),
            },
        }

    for k, bpe_arm, tok_arm in [('K256', 'bpe-K256', 'token-K256'), ('K4096', 'bpe-K4096', 'token-K4096')]:
        if bpe_arm in summary['arms'] and tok_arm in summary['arms']:
            deltas = {}
            for s in HELD_OUT_SUITES:
                b_bpb = summary['arms'][bpe_arm]['suites'][s]['lossless_bpb_mean']
                t_bpb = summary['arms'][tok_arm]['suites'][s]['lossless_bpb_mean']
                deltas[s] = round(t_bpb - b_bpb, 5)
            summary['reversal_bpb_deltas'][k] = deltas
            if summary['arms'][bpe_arm]['eq_step_suites'] and summary['arms'][tok_arm]['eq_step_suites']:
                eq_deltas = {}
                for s in HELD_OUT_SUITES:
                    eb = summary['arms'][bpe_arm]['eq_step_suites'][s]['lossless_bpb_mean']
                    et = summary['arms'][tok_arm]['eq_step_suites'][s]['lossless_bpb_mean']
                    eq_deltas[s] = round(et - eb, 5)
                summary['equal_step_bpb_deltas'][k] = eq_deltas

    (HERE / 'out' / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')

    lines = [
        '# BITS Compute-Matched Small-LM Reversal Results',
        '',
        '## Equal-Compute Held-Out Lossless Bits Per Byte (Lower Is Better)',
        '',
        '| Arm | Params | Steps | Est. Raw MB Seen | CodeNet-Fresh BPB | CodeNet-Fresh2 BPB | Express BPB | Python Repo BPB | JS Repo BPB | Catalogue-Test BPB |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
    ]
    for arm in arms:
        if arm not in summary['arms']:
            continue
        a = summary['arms'][arm]
        su = a['suites']
        mb_seen = (a['mean_raw_bytes_seen_est'] / 1e6) if a['mean_raw_bytes_seen_est'] else 0.0
        lines.append(
            f"| `{arm}` | {a['params']:,} | {a['mean_steps']} | {mb_seen:.2f} | "
            f"{su['codenet-fresh']['lossless_bpb_mean']:.4f} | "
            f"{su['codenet-fresh2']['lossless_bpb_mean']:.4f} | "
            f"{su['project-express']['lossless_bpb_mean']:.4f} | "
            f"{su['project-python']['lossless_bpb_mean']:.4f} | "
            f"{su['project-javascript']['lossless_bpb_mean']:.4f} | "
            f"{su['catalogue-test']['lossless_bpb_mean']:.4f} |"
        )

    eq_arms = [a for a in arms if a in summary['arms'] and summary['arms'][a]['eq_step_suites']]
    if eq_arms:
        step_n = summary['arms'][eq_arms[0]]['eq_step']
        lines.extend([
            '',
            f'## Equal-Step Checkpoint (`step={step_n}`) Lossless Bits Per Byte',
            '',
            '| Arm | CodeNet-Fresh BPB | CodeNet-Fresh2 BPB | Express BPB | Python Repo BPB | JS Repo BPB | Catalogue-Test BPB |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: |',
        ])
        for arm in eq_arms:
            esu = summary['arms'][arm]['eq_step_suites']
            lines.append(
                f"| `{arm}` | "
                f"{esu['codenet-fresh']['lossless_bpb_mean']:.4f} | "
                f"{esu['codenet-fresh2']['lossless_bpb_mean']:.4f} | "
                f"{esu['project-express']['lossless_bpb_mean']:.4f} | "
                f"{esu['project-python']['lossless_bpb_mean']:.4f} | "
                f"{esu['project-javascript']['lossless_bpb_mean']:.4f} | "
                f"{esu['catalogue-test']['lossless_bpb_mean']:.4f} |"
            )

    lines.extend([
        '',
        '## Downstream 200-Prompt Python Line Completion',
        '',
        '| Arm | Exact Match | AST Valid | Mean Similarity | Throughput (bytes/s) |',
        '| --- | ---: | ---: | ---: | ---: |',
    ])
    for arm in arms:
        if arm not in summary['arms']:
            continue
        c = summary['arms'][arm]['completion']
        lines.append(
            f"| `{arm}` | {100*c['exact_match_mean']:.1f}% | {100*c['ast_valid_mean']:.1f}% | "
            f"{c['similarity_mean']:.4f} | {c['bytes_per_sec_mean']:.1f} |"
        )
    (HERE / 'RESULTS.md').write_text('\n'.join(lines) + '\n')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--arms', default='bpe-K256,token-K256,bpe-K4096,token-K4096,closed-K4096')
    p.add_argument('--seeds', default='42,43')
    p.add_argument('--device', default='auto')
    p.add_argument('--wall-budget-s', type=float, default=30.0)
    p.add_argument('--eq-step', type=int, default=300)
    p.add_argument('--seq-len', type=int, default=128)
    p.add_argument('--d-model', type=int, default=128)
    p.add_argument('--n-layer', type=int, default=4)
    p.add_argument('--n-head', type=int, default=4)
    p.add_argument('--d-ff', type=int, default=512)
    p.add_argument('--batch-size', type=int, default=32)
    p.add_argument('--max-steps', type=int, default=100000)
    args = p.parse_args()

    device = resolve_device(args.device)
    arms = [a.strip() for a in args.arms.split(',') if a.strip()]
    seeds = [int(s.strip()) for s in args.seeds.split(',') if s.strip()]
    corpora = pt.load_all_corpora()
    prompts = build_completion_prompts(corpora, max_per_source=100)

    runs_dir = HERE / 'out' / 'runs'
    runs_dir.mkdir(parents=True, exist_ok=True)
    all_runs = []

    for arm in arms:
        for seed in seeds:
            print(f'[run-contract] device={device} arm={arm} seed={seed} wall_budget_s={args.wall_budget_s} seq_len={args.seq_len} d_model={args.d_model} batch={args.batch_size}', flush=True)
            res = run_single(
                arm=arm,
                seed=seed,
                corpora=corpora,
                prompts=prompts,
                device=device,
                wall_budget_s=args.wall_budget_s,
                eq_step=args.eq_step,
                seq_len=args.seq_len,
                d_model=args.d_model,
                n_layer=args.n_layer,
                n_head=args.n_head,
                d_ff=args.d_ff,
                batch_size=args.batch_size,
                max_steps=args.max_steps,
            )
            (runs_dir / f'{arm}_seed{seed}.json').write_text(json.dumps(res, indent=2) + '\n')
            all_runs.append(res)
            print(
                f'  finished {arm} seed={seed}: steps={res["steps"]}, '
                f'codenet-fresh_bpb={res["final_suites"]["codenet-fresh"]["lossless_bpb"]}, '
                f'py-repo_bpb={res["final_suites"]["project-python"]["lossless_bpb"]}, '
                f'comp_ast={res["completion"]["ast_valid_rate"]}',
                flush=True,
            )

    summarize_and_write(all_runs, arms)


if __name__ == '__main__':
    main()
