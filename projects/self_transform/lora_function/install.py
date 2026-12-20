"""Install each fitted function on stock Inkling, answer the 16 requests, then undo it exactly. No LoRA is loaded."""
import argparse
import json
from pathlib import Path
import sys
import time

import torch as t

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'inkling_warp_v14'))
from common import check, emit, runtime, sha
from live import Resident, attach, rows
from play import stamps
import functions as fn


def change(weights, kept, sign):
    shape = fn.FUNCTIONS[kept['name']][0]
    codes = {f: [fn.quantize(v, kept['bits']) for v in pair] for f, pair in kept['factors'].items()}
    start = time.perf_counter()
    moved = skipped = 0
    for i, gain in kept['gains'].items():
        k, c = kept['curve'][i % 4]
        a, b = fn.apply(weights[i], lambda z, k=k, c=c: shape(z, k, c), *codes[i % 4], gain, kept['sigma'][i], sign)
        moved, skipped = moved + a, skipped + b
    return dict(sign=sign, seconds=time.perf_counter()-start, moved=moved, skipped=skipped)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('fitted', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--arms', nargs='+', required=True)
    a = p.parse_args()
    out, fitted = a.out.resolve(), a.fitted.resolve()
    runtime('lora_function_install', 'dev-prompts.json')
    saved = {e['name'] + '-' + str(e['bits']): e['sha'] for e in
             map(json.loads, (fitted / 'events.jsonl').read_text().splitlines()) if e['event'] == 'saved'}
    fits = {}
    for arm in a.arms:
        path = fitted / (arm + '.pt')
        check(sha(path.read_bytes()) == saved[arm], arm)
        fits[arm] = t.load(path, weights_only=True)
    tok = attach()
    items = rows(tok, 'dev')
    check(len(items) == 16, 'prompts')
    session = Resident(tok)
    initial = stamps(session.weights)
    for arm, kept in fits.items():
        on = change(session.weights, kept, 1)
        emit(event='active', arm=arm, install=on, **session.facts())
        session.decode(items, arm, out)
        off = change(session.weights, kept, -1)
        check(stamps(session.weights) == initial, 'undo')
        session.verify(arm, full=True)
        emit(event='closed', arm=arm, undo=off)
    emit(event='complete', arms=len(fits), **initial)
