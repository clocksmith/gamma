"""Answers at once with only part of an adapter installed, to find which part carries the skill.

usage: parts.py OUT QUESTIONS.jsonl PART... --adapter FOLDER --window N --answer N [--gate] [--level 0.2].
At level 0 no thought can open; at 0.2 the level is written in the prompt and a thought may open, as in ask.py. Runs from the folder that holds ceam/ask.py.
"""
import argparse
import json
import os
from pathlib import Path
import time

from tokenizers import Tokenizer
import torch

import adapter
import ask
import cpu
import generate
import passes
import think
from common import check, clock, log, sha, write
from inkling import TOKENIZER

# what scales the output, what attention matches on, how distance counts, and what it carries
KINDS = dict(gate=('o_proj.gate_proj',), qk=('q_proj.linear', 'k_proj.linear'), relpos=('relative_position_bias.linear',),
             vo=('v_proj.linear', 'o_proj.linear'))
RANGES = dict(stem=range(6), core=range(6, 18), coda=range(18, 24))


def keep(part):
    """`core` keeps one range or kind of matrix, `no-core` keeps all the rest, and `core+qk` keeps what is in both."""
    if part == 'all':
        return lambda block, site: True
    if part.startswith('no-'):
        inner = keep(part[3:])
        return lambda block, site: not inner(block, site)
    names = part.split('+')
    if set(names) - set(KINDS) - set(RANGES):
        raise ValueError('part ' + part)
    return lambda block, site: all(site in KINDS[n] if n in KINDS else block in RANGES[n] for n in names)


def select(parts, pairs):
    """The matrices each part keeps. Empty parts and parts equal to another one or to the whole adapter are refused."""
    kept = {p: frozenset(k for k in pairs if keep(p)(*k)) for p in parts}
    if not all(kept.values()) or len(set(kept.values())) < len(parts) or any(k == set(pairs) for p, k in kept.items() if p != 'all'):
        raise ValueError(f'empty or equal parts { {p: len(k) for p, k in kept.items()} }')
    return kept


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, '<|content_model_end_sampling|>')]
    check(all(x is not None for x in special), 'special tokens')
    # No token equals -1, so at level 0 no lane enters the thinking stage.
    marks = special if args.level != '0' else [-1, *special[1:]]
    prepared = [(r['id'], ask.prompt(tok, r, args.level, args.window, args.answer)) for r in map(json.loads, args.questions.read_text().splitlines())]
    pairs = adapter.load(args.adapter, list(adapter.SITES) if args.gate else ask.SITES)
    kept = select(args.parts, pairs)
    cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    stock = [dict(x) for x in model.layers]
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    generate.WINDOW, generate.ANSWER = args.window, args.answer
    for part in args.parts:
        out = args.output/part
        out.mkdir(mode=0o700)
        with adapter.Installed(model.layers, pairs, keep(part)):
            parity = passes.qualify(model, tok, checks)
            begin = clock()
            for n in range(0, len(prepared), generate.LANES):
                record = generate.serve(model, tok, prepared[n:n + generate.LANES], marks, out)
                log(out/'batches.jsonl', record)
                print(part, 'completed', min(n + generate.LANES, len(prepared)), len(prepared), 'seconds', round((clock() - begin) / 1e9, 2),
                      'steps', record['steps'], flush=True)
        check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo ' + part)
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, part=part, pairs=len(kept[part]), of=len(pairs), kept=sorted(map(list, kept[part])), level=args.level,
            window=args.window, answer_cap=args.answer, adapter=sha(args.adapter/'adapter_model.safetensors'), count=len(prepared),
            data=sha(args.questions), answers=sha(out/'answers.jsonl'), worker=sha(__file__), decoder=sha(generate.__file__), threads=6,
            lanes=generate.LANES, parity=parity, serve_ns=clock() - begin, cpu_seconds=time.process_time()))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('parts', nargs='+')
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--window', type=int, required=True)
    p.add_argument('--answer', type=int, required=True)
    p.add_argument('--gate', action='store_true')
    p.add_argument('--level', default='0', choices=['0', '0.2'])
    execute(p.parse_args())
