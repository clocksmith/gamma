"""QUICK.md's round: two stock arms and one public LoRA answer the same questions, taking turns batch by batch in one process.

usage: quick.py OUT REQUESTS.jsonl EXAMPLES.jsonl --adapter FOLDER --level LEVEL [--strong LEVEL] --window N --answer N [--arms ARM...] [--share TEXT] [--prefill] [--count]
`stock` and `lora` run at the author's setting. `strong` is stock at a higher effort with solved examples as earlier turns of the chat, and
`few` is stock at the author's setting with the same examples. Row 14's pins name this file as it was before `few` and --arms were added.
Each request is an id and its messages, system turns before the user's. Each example is a question, a thought or null, and an answer. The
prompt is what the model's own chat template renders. --prefill opens the answer for every arm but `strong`, as some authors do, so they cannot
think first. Without it even level "none" leaves that to the model. The windows of `strong` and `few` grow by what the examples add.
--share reads what questions with the same text before the last TEXT have in common once for each arm (shared.py). Runs from the folder that holds cost.py and ceam/ask.py. No answer key enters this process.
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
import shared

ARMS = ('stock', 'strong', 'few', 'lora')
SHOWN = ('strong', 'few')  # stock with the solved examples
LEVELS = {'none': '0', 'minimal': '0.1', 'low': '0.2', 'medium': '0.7', 'high': '0.9'}
STOP = '<|content_model_end_sampling|>'
IMAGE = ('vision_tower.', 'multi_modal_projector.')
# adapter.NAME, and the checkpoint's own name for the text model, which row 49's file uses.
NAME = re.compile(r'(?:base_model\.model\.)?(?:model\.)?(?:language_model|llm)\.layers\.(\d+)\.(?:attn|self_attn)\.([\w.]+)\.lora_([AB])\.weight')


def text(row, level, shown=()):
    *systems, user = row['messages']
    check(all(m['role'] == 'system' for m in systems) and user['role'] == 'user' and all(set(m) == {'role', 'content'} and type(m['content']) is str
          and '<|' not in m['content'] for m in row['messages']), 'messages ' + row['id'])
    check(all(set(x) == {'question', 'thought', 'answer'} and '<|' not in x['question'] + (x['thought'] or '') + x['answer'] for x in shown), 'examples')

    def turn(who, words):
        return who + think.TEXT + words + think.END
    system, asks = '<|message_system|>', '<|message_user|>'
    return (''.join(turn(system, m['content']) for m in systems) + turn(system, 'Thinking effort level: ' + level)
            + ''.join(turn(asks, x['question']) + (think.MODEL + think.THINK + x['thought'] + think.END if x['thought'] else '') + turn(think.MODEL, x['answer']) + STOP for x in shown)
            + turn(asks, user['content']) + think.MODEL)


def prompt(tok, row, level, window, most, shown=()):
    words = text(row, level, shown)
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
    """The hash of every module of ours that this process loaded, and of the compiled experts. They all sit in the run's folder.

    torch.classes gives `_classes.py` as its file, which would read as one of ours if it existed here.
    """
    here = Path(__file__).resolve().parent
    files = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, '__file__', None)} | {here/'expert.so'}
    return {f.name: sha(f) for f in sorted(files) if f.parent == here and f.exists()}


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6 and args.window <= 8192, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, STOP)]
    check(all(x is not None for x in special), 'special tokens')
    rows = [json.loads(x) for x in args.requests.read_text().splitlines()]
    check(rows and len({r['id'] for r in rows}) == len(rows) and all(set(r) == {'id', 'messages'} for r in rows), 'requests hold an id and messages')
    shown = [json.loads(x) for x in args.examples.read_text().splitlines()]
    check(shown and not {x['question'] for x in shown} & {r['messages'][-1]['content'] for r in rows}, 'an example is one of the questions')
    if args.share:
        rows, group = shared.grouped(rows, args.share)
    arms, efforts = [a for a in ARMS if a in args.arms], list(LEVELS)
    check(len(arms) == len(args.arms) and {'stock', 'lora'} <= set(arms) and len(arms) > 2, 'a round needs stock, the LoRA and an arm with examples')
    check('strong' not in arms or args.strong and efforts.index(args.strong) > efforts.index(args.level), 'strong stock needs more effort')
    plain = [(r['id'], prompt(tok, r, LEVELS[args.level], args.window, args.answer)) for r in rows]
    ready, level, window = {}, {}, {}
    for a in arms:
        level[a], ready[a], window[a] = LEVELS[args.strong if a == 'strong' else args.level], plain, args.window
        if a in SHOWN:
            ready[a] = [(r['id'], prompt(tok, r, level[a], 8192, args.answer, shown)) for r in rows]
            window[a] += max(len(b) - len(p) for (_, p), (_, b) in zip(plain, ready[a]))
    check(max(window.values()) <= 8192, 'window')
    print(len(rows), 'questions, longest prompt', {a: max(len(p) for _, p in ready[a]) for a in arms}, 'windows', window, flush=True)
    shelf = {a: shared.Shelf(ready[a], group) for a in arms} if args.share else None
    if args.share:
        print('tokens read once', {a: sum(x.cut.values()) for a, x in shelf.items()}, 'of', {a: sum(len(p) for _, p in ready[a]) for a in arms}, flush=True)
    if args.count:
        return
    lora, image = pairs(args.adapter)
    data, examples, modules = sha(args.requests), sha(args.examples), engine()
    cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    stock = [dict(x) for x in model.layers]
    start = every(model.layers)
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    generate.ANSWER = args.answer

    def on(arm):
        return adapter.Installed(model.layers, lora if arm == 'lora' else {})

    def restored():
        check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo')

    parity, gaps, spent, switch, steps, orders = {}, {}, dict.fromkeys(arms, 0), dict.fromkeys(arms, 0), dict.fromkeys(arms, 0), []
    forced = marks(special, '0')
    for a in arms:
        (args.output/a).mkdir(mode=0o700)
        with on(a):
            parity[a] = shared.qualify(model, tok, checks)
            if args.share:
                gaps[a] = shared.warm(model, shared.Shelf(ready[a], group), shared.ends(ready[a], group))
                print(a, 'shared gap', gaps[a], flush=True)
        restored()
    for n in range(0, len(rows), generate.LANES):
        orders.append(rotation(arms, n // generate.LANES))
        for a in orders[-1]:
            generate.WINDOW = window[a]
            begin = clock()
            with on(a):
                put = clock()
                batch, marked = ready[a][n:n + generate.LANES], forced if args.prefill and a != 'strong' else special
                record = shared.serve(model, tok, batch, shelf[a], marked, args.output/a) if args.share else generate.serve(model, tok, batch, marked, args.output/a)
                done = clock()
            restored()
            end = clock()
            spent[a] += end - begin
            switch[a] += end - begin - (done - put)
            steps[a] += record['steps']
            log(args.output/a/'batches.jsonl', record)
            print(a, min(n + generate.LANES, len(rows)), '/', len(rows), 'steps', steps[a], flush=True)
    check(every(model.layers) == start, 'bytes after undo')
    loaded = engine()
    check((data, examples) == (sha(args.requests), sha(args.examples)) and modules.items() <= loaded.items(), 'a file changed during the run')
    for a in arms:
        out = args.output/a
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=a, level=level[a], prefill=args.prefill and a != 'strong', window=window[a], examples=examples if a in SHOWN else None, answer_cap=args.answer,
            count=len(rows), data=data, adapter=sha(args.adapter/'adapter_model.safetensors') if a == 'lora' else None,
            adapter_config=sha(args.adapter/'adapter_config.json') if a == 'lora' else None,
            sites=sorted({s for _, s in lora}) if a == 'lora' else None, image_weights_skipped=image if a == 'lora' else None, weights=start,
            answers=sha(out/'answers.jsonl'), batches=sha(out/'batches.jsonl'), steps=steps[a], serve_ns=spent[a], switch_ns=switch[a], orders=orders, share=args.share, shared_tokens=shelf[a].read_tokens if args.share else None, shared_gap=gaps.get(a), parity=parity[a], lanes=generate.LANES, threads=6,
            modules=loaded, cpu_seconds=time.process_time(),
            prompts=sha256(''.join(str(p) for _, p in ready[a]).encode()).hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('examples', type=Path)
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--level', choices=LEVELS, required=True)
    p.add_argument('--strong', choices=LEVELS)
    p.add_argument('--share', metavar='TEXT', help='read what questions have in common before the last TEXT once for each arm')
    p.add_argument('--arms', nargs='+', choices=ARMS, default=['stock', 'strong', 'lora'])
    p.add_argument('--window', type=int, required=True)
    p.add_argument('--answer', type=int, required=True)
    p.add_argument('--prefill', action='store_true', help='open the answer for every arm but strong, so it cannot think first')
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    execute(p.parse_args())
