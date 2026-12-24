"""QUICK.md's round: two stock arms and one public LoRA answer the same questions, taking turns batch by batch in one process.

usage: quick.py OUT REQUESTS.jsonl EXAMPLES.jsonl --adapter FOLDER --level LEVEL [--strong LEVEL] --window N --answer N [--arms ARM...] [--share TEXT] [--prefill] [--lanes N] [--count] [--device cuda --saved SAVED.pt [--gigabytes N]]
`stock` and `lora` run at the author's setting. `strong` is stock at a higher effort with solved examples as earlier turns of the chat, and
`few` is stock at the author's setting with the same examples. Row 14's pins name this file as it was before `few` and --arms were added.
Each request is an id and its messages, system turns before the user's. Each example is a question, a thought or null, and an answer. The
prompt is what the model's own chat template renders. --prefill opens the answer for every arm but `strong`, as some authors do, so they cannot
think first. Without it even level "none" leaves that to the model. The windows of `strong` and `few` grow by what the examples add.
--share reads what questions with the same text before the last TEXT have in common once for each arm (shared.py). Runs from the folder that holds cost.py and ceam/ask.py. No answer key enters this process.
--device cuda reads with device.py. SAVED.pt holds the CPU's readings with and without this LoRA (device_check.py --device cpu), and each arm has to
reproduce them before it answers. Every question then goes through shared.py, and without --share each is its own opening.
--lanes is how many questions every arm answers side by side. A GPU takes 393,216 bytes for each lane and position, so long windows need fewer.
On a GPU a batch takes its whole window at once, and an arm gives back its openings and all unused memory between two turns, so that every turn
finds the same room. It reads its openings again at the next turn. That costs seconds and changes no answer.
--more names further arms of stock in a JSON file. Each has a requests file of its own, which holds the same ids with other prompts, a level, and
whether it is shown the examples and has its answer opened, and how many more positions its thoughts get. Such a round may leave out `stock`.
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
MOST = 34  # gigabytes of GPU memory, unless --gigabytes says less. The machine's other work shares it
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


def further(path, rows, mark):
    """The arms of --more. Each names a requests file beside it, a level, whether it is shown the examples, whether its answer is opened, and how
    many more positions its thoughts get. Its prompts may add text between a question's tables and the question, and change nothing else.
    """
    check(bool(mark), '--more needs --share, whose text parts the tables from the question')
    arms = json.loads(path.read_text())
    for name, arm in arms.items():
        check(name not in ARMS and set(arm) == {'requests', 'level', 'examples', 'prefill', 'room'} and arm['level'] in LEVELS
              and type(arm['examples']) is bool and type(arm['prefill']) is bool and type(arm['room']) is int and arm['room'] >= 0, 'the settings of ' + name)
        check(type(arm['requests']) is str and re.fullmatch(r'[\w-]+\.jsonl', arm['requests']), 'a plain file name for ' + name)
        arm['path'] = path.resolve().parent/arm['requests']
        mine = [json.loads(x) for x in arm['path'].read_text().splitlines()]
        check(all(set(r) == {'id', 'messages'} for r in mine), 'requests hold an id and messages: ' + name)
        own = {r['id']: r for r in mine}
        check(len(own) == len(mine) and set(own) == {r['id'] for r in rows}, 'the questions of ' + name)
        arm['rows'] = [own[r['id']] for r in rows]
        for r, x in zip(rows, arm['rows']):
            (*systems, user), (*others, said) = r['messages'], x['messages']
            tables, question = user['content'].rsplit(mark, 1)
            check(others == systems and said['role'] == 'user' and said['content'].startswith(tables) and said['content'].endswith(mark + question), f"{name} changes {r['id']}")
    return arms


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
            h.update(layers[block][f'self_attn.{site}.weight'].contiguous().view(torch.int32).cpu().numpy().tobytes())
    return h.hexdigest()


def engine():
    """The hash of every module of ours that this process loaded, and of the compiled experts. They all sit in the run's folder.

    torch.classes gives `_classes.py` as its file, which would read as one of ours if it existed here.
    """
    here = Path(__file__).resolve().parent
    files = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, '__file__', None)} | {here/'expert.so'}
    return {f.name: sha(f) for f in sorted(files) if f.parent == here and f.exists()}


def reads(model, saved, arm):
    """The GPU's stand-in for the pinned reader: device_check.py's tests 1 to 3 on the CPU's saved readings for these weights."""
    from device_check import alone, judge, passed, steady, watched
    found = []
    for ids, one in zip(saved['asks'], saved['arms']['lora' if arm == 'lora' else 'stock'], strict=True):
        (h, _), own, loss = watched(model, ids, one['picks'].to(model.device).long())
        del _  # the cache, whose room the next tokens need
        near = judge(one, h.cpu(), [t for part in h.split(256) for t in model.top(part)], own.cpu(), loss.cpu())
        free = alone(model, ids, one)
        check(passed(near) and steady(free), f'the GPU reads {arm} unlike the CPU: {near} {free}')
        found.append(near)
    return dict(prompts=[len(x) for x in saved['asks']], gap=max(x['gap'] for x in found), other_picks=sum(x['other_picks'] for x in found), widest=max(x['widest'] for x in found))


@torch.inference_mode()
def execute(args):
    gpu = args.device == 'cuda'
    check((gpu or torch.get_num_threads() == 6) and args.window <= 8192 and gpu == bool(args.saved) and 0 < args.lanes <= 12, 'worker configuration')
    generate.LANES = args.lanes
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
    elif gpu:
        group = {r['id']: n for n, r in enumerate(rows)}
    more, efforts = further(args.more, rows, args.share) if args.more else {}, list(LEVELS)
    arms = [a for a in (*ARMS, *more) if a in args.arms]
    check(len(arms) == len(args.arms) and {'lora'} | (set() if more else {'stock'}) <= set(arms) and len(arms) > 2, 'a round needs stock, the LoRA and an arm with examples')
    opened = {a: more[a]['prefill'] if a in more else args.prefill and a != 'strong' for a in arms}
    check('strong' not in arms or args.strong and efforts.index(args.strong) > efforts.index(args.level), 'strong stock needs more effort')
    plain = [(r['id'], prompt(tok, r, LEVELS[args.level], args.window, args.answer)) for r in rows]
    ready, level, window = {}, {}, {}
    for a in arms:
        own = more.get(a, dict(level=args.strong if a == 'strong' else args.level, examples=a in SHOWN, room=0, rows=rows))
        level[a], ready[a], window[a] = LEVELS[own['level']], plain, args.window
        if a in SHOWN or a in more:
            ready[a] = [(r['id'], prompt(tok, r, level[a], 8192, args.answer, shown if own['examples'] else ())) for r in own['rows']]
            window[a] += own['room'] + max(0, *(len(b) - len(p) for (_, p), (_, b) in zip(plain, ready[a])))
    check(max(window.values()) <= 8192, 'window')
    print(len(rows), 'questions, longest prompt', {a: max(len(p) for _, p in ready[a]) for a in arms}, 'windows', window, flush=True)
    shelf = {a: shared.Shelf(ready[a], group) for a in arms} if args.share or gpu else None
    if args.share:
        print('tokens read once', {a: sum(x.cut.values()) for a, x in shelf.items()}, 'of', {a: sum(len(p) for _, p in ready[a]) for a in arms},
              'and one at a time', {a: sum(len(p) - shelf[a].cut[group[i]] for i, p in ready[a]) for a in arms}, flush=True)
    if args.count:
        return
    lora, image = pairs(args.adapter)
    data, examples, modules = sha(args.requests), sha(args.examples), engine()
    asked = {more[a]['path']: sha(more[a]['path']) for a in arms if a in more}
    cpu.guard((args.gigabytes + 30) / 1.0737 if gpu else 60)  # what it may take, and 30 GB for the rest of the machine
    args.output.mkdir(mode=0o700)
    if gpu:
        import device
        saved = torch.load(args.saved, map_location='cpu')
        check(saved['pin'] == cpu.PIN and set(saved['arms']) == {'stock', 'lora'}, 'the saved readings')
        torch.cuda.set_per_process_memory_fraction(args.gigabytes * 1e9 / torch.cuda.get_device_properties(0).total_memory)
        lora = {k: tuple(x.to(args.device) for x in ab) for k, ab in lora.items()}
        torch.set_default_device(args.device)  # after cpu.guard, which refuses any other default
    model = device.Reader(root, args.device) if gpu else passes.Folded(root)
    settle = torch.cuda.synchronize if gpu else lambda: None  # so that the clock does not run ahead of the GPU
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
            parity[a] = shared.qualify(model, tok, checks) | (dict(cpu=reads(model, saved, a)) if gpu else {})
            if shelf:
                gaps[a] = shared.warm(model, shared.Shelf(ready[a], group), shared.ends(ready[a], group))
                print(a, 'shared gap', gaps[a], flush=True)
        restored()
    for n in range(0, len(rows), generate.LANES):
        orders.append(rotation(arms, n // generate.LANES))
        for a in orders[-1]:
            generate.WINDOW = window[a]
            if gpu:
                torch.cuda.empty_cache()  # pieces that the last turn left would be too small for this one
            begin = clock()
            with on(a):
                settle()
                put = clock()
                batch, marked = ready[a][n:n + generate.LANES], forced if opened[a] else special
                record = shared.serve(model, tok, batch, shelf[a], marked, args.output/a) if shelf else generate.serve(model, tok, batch, marked, args.output/a)
                done = clock()
                if gpu:
                    shelf[a].kept.clear()  # with many arms their openings would take several gigabytes beside another arm's cache
            restored()
            end = clock()
            spent[a] += end - begin
            switch[a] += end - begin - (done - put)
            steps[a] += record['steps']
            log(args.output/a/'batches.jsonl', record)
            print(a, min(n + generate.LANES, len(rows)), '/', len(rows), 'steps', steps[a], flush=True)
    check(every(model.layers) == start, 'bytes after undo')
    loaded = engine()
    check((data, examples) == (sha(args.requests), sha(args.examples)) and all(sha(k) == v for k, v in asked.items()) and modules.items() <= loaded.items(), 'a file changed during the run')
    for a in arms:
        out = args.output/a
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=a, level=level[a], prefill=opened[a], window=window[a], examples=examples if a in SHOWN or a in more and more[a]['examples'] else None, requests=asked[more[a]['path']] if a in more else data, answer_cap=args.answer,
            count=len(rows), data=data, adapter=sha(args.adapter/'adapter_model.safetensors') if a == 'lora' else None,
            adapter_config=sha(args.adapter/'adapter_config.json') if a == 'lora' else None,
            sites=sorted({s for _, s in lora}) if a == 'lora' else None, image_weights_skipped=image if a == 'lora' else None, weights=start,
            answers=sha(out/'answers.jsonl'), batches=sha(out/'batches.jsonl'), steps=steps[a], serve_ns=spent[a], switch_ns=switch[a], orders=orders, share=args.share, shared_tokens=shelf[a].read_tokens if shelf else None, openings_kept=not gpu if shelf else None, shared_gap=gaps.get(a), parity=parity[a], lanes=generate.LANES, threads=torch.get_num_threads(),
            device=args.device, saved=sha(args.saved) if gpu else None, gpu_bytes=torch.cuda.max_memory_reserved() if gpu else None,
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
    p.add_argument('--more', type=Path, help='a JSON file with further arms of stock, beside their requests files')
    p.add_argument('--arms', nargs='+', default=['stock', 'strong', 'lora'])
    p.add_argument('--window', type=int, required=True)
    p.add_argument('--answer', type=int, required=True)
    p.add_argument('--prefill', action='store_true', help='open the answer for every arm but strong, so it cannot think first')
    p.add_argument('--lanes', type=int, default=generate.LANES, help='questions side by side, the same for every arm')
    p.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    p.add_argument('--saved', type=Path, help="the CPU's readings that a GPU has to reproduce first, from device_check.py --device cpu")
    p.add_argument('--gigabytes', type=float, default=MOST, help='the most GPU memory it may take')
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    execute(p.parse_args())
