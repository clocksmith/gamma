"""PLAN.md: fits an ordinary LoRA to answer odd-one-out at once. The loop, its loss and its checks are ../../wgsl/lora/train.py's.

usage: train.py DATA OUT [--check]      on Jupiter. DATA holds train.jsonl and held.jsonl. WGSL names the folder of the earlier train.py; ST14, IW12_SERVICE and MODEL as there
Writes OUT/lora, the round with the lowest loss on the held-out puzzles, in the form that quick.py reads.
"""
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys
import time

import torch as t

sys.path.insert(0, os.environ['WGSL'])
import train as wgsl
from common import check, emit, runtime, sha

LEVEL, RANK, SCALE, RATE, WIDTH, EVERY, SEED = '0.2', 8, 1., 1e-3, 8, 10, 2026
SITES = ('q_proj.linear', 'k_proj.linear', 'v_proj.linear')


def rows(tok, path):
    """The prompt that quick.py makes for an opened answer, then the word and the end of the turn."""
    text, end, found = '<|content_text|>', '<|end_message|>', []
    for r in map(json.loads, path.read_text().splitlines()):
        before = ('<|message_system|>' + text + 'Thinking effort level: ' + LEVEL + end + '<|message_user|>' + text + r['ask'] + end + '<|message_model|>')
        ids, goal = tok.encode(before, add_special_tokens=False).ids + tok.encode(text, add_special_tokens=False).ids, tok.encode(r['answer'] + end, add_special_tokens=False).ids
        check(tok.decode(goal, skip_special_tokens=False) == r['answer'] + end and len(ids) + len(goal) <= 100, 'row ' + r['case'])
        found.append(dict(case=r['case'], epoch=r.get('epoch', 0), ids=ids, goal=goal, prompt=sha256(str(ids[:-1]).encode()).hexdigest()))
    return found


def batches(items, epoch):
    order = sorted((x for x in items if x['epoch'] == epoch), key=lambda x: sha256(f"odd/{epoch}/{x['case']}".encode()).digest())
    return [order[i:i + WIDTH] for i in range(0, len(order), WIDTH)]


def validate(session, held, step):
    total = hits = count = 0
    for batch in batches(held, 0):
        value, right, n = wgsl.loss_on(session, batch)
        total, hits, count = total + value * n, hits + right, count + n
    emit(event='validation', step=step, loss=total / count, hits=hits, count=count)
    return total / count


def export(state, folder):
    """PEFT's own file layout, in FP32."""
    folder.mkdir()
    head, blobs, at = {}, [], 0
    for i in state['a']:
        for half, x in (('A', state['a'][i]), ('B', state['b'][i])):
            blob = x.contiguous().numpy().tobytes()
            head[f'base_model.model.model.language_model.layers.{i // 4}.self_attn.{SITES[i % 4]}.lora_{half}.weight'] = dict(dtype='F32', shape=list(x.shape), data_offsets=[at, at + len(blob)])
            blobs.append(blob)
            at += len(blob)
    text = json.dumps(head).encode()
    text += b' ' * (-len(text) % 8)
    (folder/'adapter_model.safetensors').write_bytes(len(text).to_bytes(8, 'little') + text + b''.join(blobs))
    (folder/'adapter_config.json').write_text(json.dumps(dict(peft_type='LORA', task_type='CAUSAL_LM', r=RANK, lora_alpha=RANK * SCALE, target_modules=['linear'], bias='none')))
    return sha((folder/'adapter_model.safetensors').read_bytes())


def main(data, out, only_check):
    runtime('odd_lora', 'train.jsonl')
    tok = wgsl.attach()
    train, held = rows(tok, data/'train.jsonl'), rows(tok, data/'held.jsonl')
    epochs = sorted({x['epoch'] for x in train})
    check(epochs == list(range(1, len(epochs) + 1)) and not {x['case'] for x in train} & {x['case'] for x in held}, 'rows')
    plan = [b for e in epochs for b in batches(train, e)]
    emit(event='inputs', data={n: sha((data/n).read_bytes()) for n in ('train.jsonl', 'held.jsonl')}, train=len(train), held=len(held), updates=len(plan), epochs=len(epochs),
         rank=RANK, scale=SCALE, rate=RATE, width=WIDTH, longest=max(len(x['ids']) + len(x['goal']) for x in train + held), first_prompt=held[0]['prompt'])
    if only_check:
        return
    session = wgsl.Resident(tok)
    initial = wgsl.stamps(session.weights)
    lora = wgsl.Lora(session.weights, RANK, SCALE, SEED)
    leaves = [v for side in (lora.a, lora.b) for v in side.values()]
    opt, sites = t.optim.Adam(leaves, lr=RATE, foreach=False), [session.weights[i] for i in lora.sites]
    first = validate(session, held, 0)
    best, state = (math.inf, 0), None
    for step, batch in enumerate(plan, 1):
        start = time.perf_counter()
        for group in opt.param_groups:
            group['lr'] = RATE * min(step / 10, 1) * .5 * (1 + math.cos(math.pi * step / (len(plan) + 1)))
        value, hits, n, grads = wgsl.loss_on(session, batch, sites)
        lora.contract(grads)
        del grads
        norm = float(t.nn.utils.clip_grad_norm_(leaves, 1., error_if_nonfinite=True))
        opt.step()
        opt.zero_grad(set_to_none=True)
        lora.on()
        emit(event='update', step=step, of=len(plan), loss=value, hits=hits, count=n, norm=norm, seconds=time.perf_counter() - start)
        if step % EVERY == 0 or step == len(plan):
            value = validate(session, held, step)
            if value < best[0]:
                best, state = (value, step), dict(a={i: v.detach().clone() for i, v in lora.a.items()}, b={i: v.detach().clone() for i, v in lora.b.items()}, facts=session.facts())
    lora.off()
    check(wgsl.stamps(session.weights) == initial, 'restore')
    session.verify('odd_lora', full=True)
    emit(event='complete', first_loss=first, best_loss=best[0], best_step=best[1], facts_kept=state['facts']['kept'], adapter=export(state, out/'lora'))


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), '--check' in sys.argv)
