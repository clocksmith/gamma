"""QUICK.md's round: stock and one public LoRA answer the same questions at its author's setting, taking turns batch by batch in one process.

usage: quick.py OUT REQUESTS.jsonl --adapter FOLDER --level LEVEL --window N --answer N [--prefill] [--count]
Each request is an id and its messages, system turns before the user's. The prompt is what the model's own chat template renders. --prefill opens
the answer for the model, as some authors do, so it cannot think first. Without it even level "none" leaves that to the model. Runs from the folder that holds cost.py and ceam/ask.py. No answer key enters this process.
"""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import sys
import time

from tokenizers import Tokenizer
import torch

import adapter
import cpu
import generate
import passes
import think
from common import check, clock, log, sha, write
from cost import marks, rotation
from inkling import TOKENIZER

ARMS = ('stock', 'lora')
LEVELS = {'none': '0', 'minimal': '0.1', 'low': '0.2', 'medium': '0.7', 'high': '0.9'}
IMAGE = ('vision_tower.', 'multi_modal_projector.')
# adapter.NAME, and the checkpoint's own name for the text model, which row 49's file uses.
NAME = re.compile(r'(?:base_model\.model\.)?(?:model\.)?(?:language_model|llm)\.layers\.(\d+)\.(?:attn|self_attn)\.([\w.]+)\.lora_([AB])\.weight')


def text(row, level):
    *systems, user = row['messages']
    check(all(m['role'] == 'system' for m in systems) and user['role'] == 'user' and all(set(m) == {'role', 'content'} and type(m['content']) is str
          and '<|' not in m['content'] for m in row['messages']), 'messages ' + row['id'])
    turn = '<|message_system|><|content_text|>{}' + think.END
    return (''.join(turn.format(m['content']) for m in systems) + turn.format('Thinking effort level: ' + level)
            + '<|message_user|><|content_text|>' + user['content'] + think.END + think.MODEL)


def prompt(tok, row, level, window, most):
    words = text(row, level)
    ids = tok.encode(words, add_special_tokens=False).ids
    check(tok.decode(ids, skip_special_tokens=False) == words, 'encoding ' + row['id'])
    check(len(ids) + most + 6 < window, f"{row['id']} leaves no room: {len(ids)} tokens")
    return ids


def pairs(folder, blocks=24):
    """The LoRA as (A, scale * B) for each block and attention weight, and how many image weights were left out.

    adapter.load wants its sites named and refuses anything else. This reads which sites the file holds. An image weight cannot change an
    answer to a text question, so it is skipped and counted. Any other weight we cannot install is an error.
    """
    config = json.loads((folder/'adapter_config.json').read_text())
    rank = config['r']
    check(config['peft_type'] == 'LORA' and config.get('bias', 'none') == 'none' and not any(config.get(k) for k in adapter.OFF), 'adapter settings')
    raw = (folder/'adapter_model.safetensors').read_bytes()
    size = int.from_bytes(raw[:8], 'little')
    head = json.loads(raw[8:8 + size])
    head.pop('__metadata__', None)
    halves, image = {}, 0
    for key, item in head.items():
        if any(part in key for part in IMAGE):
            image += 1
            continue
        found = NAME.fullmatch(key)
        site = found and adapter.SHORT.get(found[2], found[2])
        check(site in adapter.SITES, 'a weight we cannot install: ' + key)
        _, inputs, outputs = adapter.SITES[site]
        shape = (rank, inputs) if found[3] == 'A' else (outputs, rank)
        start, end = item['data_offsets']
        kind = adapter.KINDS[item['dtype']]
        check(tuple(item['shape']) == shape and end - start == math.prod(shape) * kind.itemsize, 'shape ' + key)
        at = int(found[1]), site, found[3]
        check(at not in halves, 'repeated weight ' + key)
        halves[at] = torch.frombuffer(bytearray(raw[8 + size + start:8 + size + end]), dtype=kind).view(shape).float()
        check(bool(torch.isfinite(halves[at]).all()), 'nonfinite ' + key)
    sites = {s for _, s, _ in halves}
    check(sites and set(halves) == {(b, s, h) for b in range(blocks) for s in sites for h in 'AB'}, 'missing weights')
    out = {(b, s): (halves[b, s, 'A'], halves[b, s, 'B'] * (config['lora_alpha'] / rank)) for b in range(blocks) for s in sites}
    check(any(bool(b.any()) for _, b in out.values()), 'the LoRA changes nothing')
    return out, image


def every(layers):
    """One hash over the bytes of all six attention matrices in every block."""
    h = sha256()
    for block in range(24):
        for site in adapter.SITES:
            h.update(layers[block][f'self_attn.{site}.weight'].contiguous().view(torch.int32).numpy().tobytes())
    return h.hexdigest()


def engine():
    """The hash of every module of ours that this process loaded, and of the compiled experts. They all sit in the run's folder."""
    here = Path(__file__).resolve().parent
    files = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, '__file__', None)} | {here/'expert.so'}
    return {f.name: sha(f) for f in sorted(files) if f.parent == here}


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6 and args.window <= 8192, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, '<|content_model_end_sampling|>')]
    check(all(x is not None for x in special), 'special tokens')
    rows = [json.loads(x) for x in args.requests.read_text().splitlines()]
    check(rows and len({r['id'] for r in rows}) == len(rows) and all(set(r) == {'id', 'messages'} for r in rows), 'requests hold an id and messages')
    level = LEVELS[args.level]
    ready = [(r['id'], prompt(tok, r, level, args.window, args.answer)) for r in rows]
    print(len(rows), 'questions, longest prompt', max(len(p) for _, p in ready), flush=True)
    if args.count:
        return
    lora, image = pairs(args.adapter)
    data = sha(args.requests)
    cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    stock = [dict(x) for x in model.layers]
    start = every(model.layers)
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    generate.WINDOW, generate.ANSWER = args.window, args.answer

    def on(arm):
        return adapter.Installed(model.layers, lora if arm == 'lora' else {})

    def restored():
        check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo')

    parity, spent, switch, steps, orders = {}, dict.fromkeys(ARMS, 0), dict.fromkeys(ARMS, 0), dict.fromkeys(ARMS, 0), []
    opening = marks(special, '0') if args.prefill else special
    for a in ARMS:
        (args.output/a).mkdir(mode=0o700)
        with on(a):
            parity[a] = passes.qualify(model, tok, checks)
        restored()
    for n in range(0, len(ready), generate.LANES):
        orders.append(rotation(ARMS, n // generate.LANES))
        for a in orders[-1]:
            begin = clock()
            with on(a):
                put = clock()
                record = generate.serve(model, tok, ready[n:n + generate.LANES], opening, args.output/a)
                done = clock()
            restored()
            end = clock()
            spent[a] += end - begin
            switch[a] += end - begin - (done - put)
            steps[a] += record['steps']
            log(args.output/a/'batches.jsonl', record)
            print(a, min(n + generate.LANES, len(ready)), '/', len(ready), 'steps', steps[a], flush=True)
    check(every(model.layers) == start, 'bytes after undo')
    check(data == sha(args.requests), 'the questions changed')
    modules = engine()
    for a in ARMS:
        out = args.output/a
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=a, level=level, prefill=args.prefill, window=args.window, answer_cap=args.answer,
            count=len(rows), data=data, adapter=sha(args.adapter/'adapter_model.safetensors') if a == 'lora' else None,
            adapter_config=sha(args.adapter/'adapter_config.json') if a == 'lora' else None,
            sites=sorted({s for _, s in lora}) if a == 'lora' else None, image_weights_skipped=image if a == 'lora' else None, weights=start,
            answers=sha(out/'answers.jsonl'), batches=sha(out/'batches.jsonl'), steps=steps[a], serve_ns=spent[a], switch_ns=switch[a], orders=orders, parity=parity[a], lanes=generate.LANES, threads=6,
            modules=modules, cpu_seconds=time.process_time(),
            prompts=sha256(''.join(str(p) for _, p in ready).encode()).hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--level', choices=LEVELS, required=True)
    p.add_argument('--window', type=int, required=True)
    p.add_argument('--answer', type=int, required=True)
    p.add_argument('--prefill', action='store_true', help='open the answer for the model, so it cannot think first')
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    execute(p.parse_args())
