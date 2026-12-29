"""PILOT.md's stock Inkling runner for ATIS lesson retention (adapted from ../intents/intent_read.py).

usage: sql_read.py once OUT QUESTIONS.jsonl --opening N
       sql_read.py once none QUESTIONS.jsonl --count [--sql-lengths TRAIN_SQL0.jsonl]
       sql_read.py once none PREFLIGHT66.jsonl --count --preflight

Runs strictly greedy at once without a thought on Jupiter's processor, with a clean state for each
request and a FIXED kept opening (`--opening N`, never computed from the selected prompts).
Changes from ../intents/intent_read.py:
  1. Drops `thought` and `states` arms (keeps greedy `once` only, opened=True, thought_cap=0).
  2. Raises WINDOW from 3072 to 5120 and ANSWER from 8 to 1280.
  3. Requires `--opening N` for runs so both stages share the exact preflight opening length; runs
     shared.warm() on a separate thrown-away Shelf, then answers on a fresh Shelf with `--opening N`.
  4. Adds `--preflight` (checks all 66 paired prompts before draw: pairs differing in tokens,
     prompts exceeding 3,833, common opening length) and `--sql-lengths` in `--count` mode.
"""
import argparse
from hashlib import sha256
import inspect
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy
from tokenizers import Tokenizer
import torch

import cpu
import generate
import passes
import quick
import shared
import think
from common import check, clock, sha, write
from cost import marks
from inkling import TOKENIZER

LEVEL, WINDOW, ANSWER, LANES, THOUGHT = '0.2', 5120, 1280, 12, dict(once=0)
PROMPT_TOKEN_LIMIT = WINDOW - ANSWER - 7  # 3,833 (matches quick.prompt: len(ids) + ANSWER + 6 < WINDOW)
EXPECTED_PREFLIGHT_PAIRS = 33
SEC_PER_ONCE_TOK = 0.048
SEC_PER_STEP_TOK_MEASURED = 0.118
SEC_PER_STEP_TOK_UPPER = 0.172
LEARNING_SEC = 26.0
STARTUP_SEC = 150.0


def capped(most):
    """shared.serve with a limit on the thought (0 in `once`)."""
    source, old = inspect.getsource(shared.serve), 'room=generate.WINDOW - len(ids) - most - 6)'
    check(source.count(old) == 1, 'the answer loop')
    scope = dict(vars(shared))
    exec(compile(source.replace(old, f'room=min({most}, generate.WINDOW - len(ids) - most - 6))'), 'serve', 'exec'), scope)
    return scope['serve']


def encode_prompt_unchecked(tok, row):
    """Encode one user prompt through quick.text without rejecting over-limit lengths (for preflight)."""
    words = quick.text(dict(id=row['id'], messages=[dict(role='user', content=row['text'])]), LEVEL, ())
    ids = tok.encode(words, add_special_tokens=False).ids
    check(tok.decode(ids, skip_special_tokens=False) == words, 'encoding ' + row['id'])
    return ids


def prompts(tok, rows, arm):
    room = ANSWER + THOUGHT[arm]
    return [(r['id'], quick.prompt(tok, dict(id=r['id'], messages=[dict(role='user', content=r['text'])]), LEVEL, WINDOW, room)) for r in rows]


def fixed_shelf(ready, opening):
    """Create a fresh Shelf locked to the exact fixed token opening length."""
    check(isinstance(opening, int) and opening > 0, f'invalid fixed opening: {opening}')
    head = ready[0][1][:opening]
    check(all(len(ids) > opening and ids[:opening] == head for _, ids in ready), 'prompts do not share the fixed opening')
    shelf = shared.Shelf(ready, {i: 0 for i, _ in ready})
    shelf.cut = {0: opening}
    return shelf


def answers(model, tok, special, ready, arm, out, opening):
    generate.WINDOW, generate.ANSWER = WINDOW, ANSWER
    # Warm-up check uses its own Shelf, thrown away afterwards; answers use a fresh Shelf with the fixed opening.
    warm_shelf = fixed_shelf(ready, opening)
    warm = shared.warm(model, warm_shelf, shared.ends(ready, warm_shelf.group))
    warm_read_once = warm_shelf.read_tokens
    del warm_shelf

    shelf = fixed_shelf(ready, opening)
    serve = capped(THOUGHT[arm])
    spent = dict(steps=0, read_alone=0, decode_ns=0, prefill_ns=0)
    for n in range(0, len(ready), LANES):
        record = serve(model, tok, ready[n:n + LANES], shelf, marks(special, '0'), out)
        for key, name in dict(steps='steps', read_alone='asked', decode_ns='decode_ns', prefill_ns='prefill_ns').items():
            spent[key] += record[name]
        print(arm, min(n + LANES, len(ready)), '/', len(ready), spent, flush=True)
    return dict(
        spent,
        fixed_opening=opening,
        warm_read_once=warm_read_once,
        read_once=shelf.read_tokens,
        warm=warm,
        answers=sha(out/'answers.jsonl'),
    )


def preflight_report(tok, rows, *, expected_pairs=EXPECTED_PREFLIGHT_PAIRS):
    """Token preflight on all 66 paired prompts before draw: no model loaded."""
    check(len(rows) > 0 and len(rows) % 2 == 0, 'preflight requires paired prompts (even count)')
    all_ids = [encode_prompt_unchecked(tok, r) for r in rows]
    n_pairs = len(rows) // 2
    pairs_differ = 0
    for k in range(n_pairs):
        if all_ids[2 * k] != all_ids[2 * k + 1]:
            pairs_differ += 1
    exceeding = sum(1 for ids in all_ids if len(ids) > PROMPT_TOKEN_LIMIT)
    common_opening = shared.common(all_ids)
    passed = (n_pairs == expected_pairs) and (pairs_differ == n_pairs) and (exceeding == 0) and (common_opening > 0)
    return dict(
        preflight_prompts=len(rows),
        preflight_pairs=n_pairs,
        pairs_differing_in_tokens=pairs_differ,
        prompt_token_limit=PROMPT_TOKEN_LIMIT,
        prompts_exceeding_limit=exceeding,
        longest_prompt=max(len(ids) for ids in all_ids),
        common_opening_tokens=common_opening,
        window=WINDOW,
        answer_cap=ANSWER,
        preflight_passed=passed,
    )


def price_report(tok, ready, sql_lengths_path, opening=None):
    """Report exact Inkling-tokenizer prompt sizes, train SQL length quantiles, and runtime pricing."""
    total = sum(len(p) for _, p in ready)
    once = opening if (opening is not None and opening > 0) else shared.common([p for _, p in ready])
    read_alone = total - once * len(ready)
    mean_alone = read_alone / float(len(ready))
    out = dict(
        prompts=len(ready),
        window=WINDOW,
        answer_cap=ANSWER,
        prompt_token_limit=PROMPT_TOKEN_LIMIT,
        longest_prompt=max(len(p) for _, p in ready),
        read_once=once,
        read_alone=read_alone,
        mean_read_alone=round(mean_alone, 2),
    )
    if sql_lengths_path is not None:
        sql_rows = [json.loads(x) for x in Path(sql_lengths_path).read_text(encoding='utf-8').splitlines() if x.strip()]
        lens = numpy.array([len(tok.encode(r['sql'], add_special_tokens=False).ids) for r in sql_rows], dtype=numpy.int64)
        cut_count = int((lens > ANSWER).sum())
        mean_w = float(lens.mean())
        out['train_sql0'] = dict(
            count=int(len(lens)),
            min=int(lens.min()),
            p50=int(numpy.percentile(lens, 50)),
            mean=round(mean_w, 2),
            p90=int(numpy.percentile(lens, 90)),
            p95=int(numpy.percentile(lens, 95)),
            p99=int(numpy.percentile(lens, 99)),
            max=int(lens.max()),
            exceeding_answer_cap=cut_count,
            share_exceeding_answer_cap=round(cut_count / float(len(lens)), 5),
        )

        # Exact projected seconds for THIS prompt file's actual read_alone tokens at 0.118 s/tok
        # (including start-up and both opening readings: warm-up thrown away + fresh answer Shelf)
        drawn_sec_0118 = STARTUP_SEC + 2.0 * once * SEC_PER_ONCE_TOK + (read_alone + len(ready) * mean_w) * SEC_PER_STEP_TOK_MEASURED
        out['this_file_run_seconds_at_0118'] = round(drawn_sec_0118, 1)

        def est_min(n_ans, sec_per_tok):
            secs = STARTUP_SEC + LEARNING_SEC + 2.0 * once * SEC_PER_ONCE_TOK + n_ans * (mean_alone + mean_w) * sec_per_tok
            return round(secs / 60.0, 2)

        m24 = est_min(24, SEC_PER_STEP_TOK_MEASURED)
        m24_hi = est_min(24, SEC_PER_STEP_TOK_UPPER)
        m66 = est_min(66, SEC_PER_STEP_TOK_MEASURED)
        m66_hi = est_min(66, SEC_PER_STEP_TOK_UPPER)
        if m66 <= 60.0:
            choice = 'all33_fits_60m'
        elif m24 <= 60.0:
            choice = 'pilot12_then_rest21'
        else:
            choice = 'STOP_OVER_60M'
        out['pricing_minutes'] = dict(
            answers_24_measured_rate=m24,
            answers_24_upper_rate=m24_hi,
            answers_66_measured_rate=m66,
            answers_66_upper_rate=m66_hi,
            sec_per_answer_24_measured=round((m24 * 60.0) / 24.0, 1),
            sec_per_answer_66_measured=round((m66 * 60.0) / 66.0, 1),
            recommended_schedule=choice,
        )
    return out


@torch.inference_mode()
def execute(args):
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, quick.STOP)]
    check(all(x is not None for x in special), 'special tokens')
    lines = lambda name: [json.loads(x) for x in Path(name).read_text().splitlines()]
    rows = lines(args.questions)
    check(len({r['id'] for r in rows}) == len(rows) > 1 and all(set(r) == {'id', 'text'} for r in rows), 'questions')

    if args.preflight:
        check(args.count, '--preflight must be used with --count')
        rep = preflight_report(tok, rows)
        print(json.dumps(rep, indent=2, sort_keys=True), flush=True)
        if not rep['preflight_passed']:
            sys.exit(3)
        return

    ready = prompts(tok, rows, args.arm)
    if args.count:
        summary = price_report(tok, ready, args.sql_lengths, opening=args.opening)
        print(json.dumps(summary, indent=2, sort_keys=True), flush=True)
        return

    check(args.opening is not None and args.opening > 0, 'pass --opening N from preflight for model runs')
    # Verify fixed opening before loading model weights
    head = ready[0][1][:args.opening]
    check(all(len(ids) > args.opening and ids[:args.opening] == head for _, ids in ready), 'prompts do not share --opening N')

    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    data, modules = sha(args.questions), quick.engine()
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    start = quick.every(model.layers)
    parity = shared.qualify(model, tok, lines('practice_hard.jsonl')[:2])
    far = generate.past_window(model, tok, lines('practice.jsonl'))
    print('the reader equals the pinned one', parity, 'past 1,024', far, flush=True)
    found = answers(model, tok, special, ready, args.arm, args.output, args.opening)
    check(quick.every(model.layers) == start and sha(args.questions) == data and modules.items() <= quick.engine().items(), 'a file or a weight changed during the run')
    write(args.output/'receipt.json', dict(
        found, arm=args.arm, model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, level=LEVEL, opened=True, thought_cap=THOUGHT[args.arm], window=WINDOW, answer_cap=ANSWER,
        lanes=LANES, count=len(rows), data=data, weights=start, parity=parity, far=far, threads=torch.get_num_threads(), modules=quick.engine(), cpu_seconds=time.process_time(),
        peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024, prompts=sha256(''.join(str(p) for _, p in ready).encode()).hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('arm', choices=('once',))
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('--opening', type=int, default=None, help='Fixed token opening length from preflight (required for runs)')
    p.add_argument('--count', action='store_true', help='print real tokenizer sizes/pricing and stop before loading the model')
    p.add_argument('--preflight', action='store_true', help='preflight all 66 paired prompts before draw (with --count)')
    p.add_argument('--sql-lengths', type=Path, default=None, help='optional train_sql0.jsonl for real tokenizer SQL length quantiles')
    execute(p.parse_args())
