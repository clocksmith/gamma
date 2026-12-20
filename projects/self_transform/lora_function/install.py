"""Install each fitted function on stock Inkling, answer the 16 requests, then undo it exactly. No LoRA is loaded."""
import argparse
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'inkling_warp_v14'))
from common import SHAPES, check, emit, runtime, sha
from live import Resident, attach, rows
from play import stamps
import functions as fn


def change(weights, kept, sign):
    shape = fn.FUNCTIONS[kept['name']][0]
    start = time.perf_counter()
    moved = skipped = 0
    for i, gain in kept['gains'].items():
        k, c = kept['curve'][i % 4]
        a, b = fn.apply(weights[i], lambda z, k=k, c=c: shape(z, k, c), *kept['factors'][i % 4], gain, kept['sigma'][i], sign)
        moved, skipped = moved + a, skipped + b
    return dict(sign=sign, seconds=time.perf_counter()-start, moved=moved, skipped=skipped)


def finished(events, status):
    """File hashes from a fitting run that ended cleanly, named its winners and scored every file it saved."""
    def of(kind):
        return [e for e in events if e['event'] == kind]

    def key(e):
        return e['name'] + '-' + str(e['bits'])
    saved = {key(e): e['sha'] for e in of('saved')}
    last = events[-1] if events else {}
    check(status.strip() == '0' and last.get('event') == 'complete' and last['fits'] == len(saved) == len(of('saved')) > 0,
          'the fitting run did not finish')
    check({key(e) for e in of('scored')} == set(saved), 'a saved file was never scored')
    check({e['bits'] for e in of('winner')} == {e['bits'] for e in of('saved')} and {key(e) for e in of('winner')} <= set(saved),
          'no recorded winner')
    return saved


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('fitted', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--arms', nargs='+', required=True)
    a = p.parse_args()
    out, fitted = a.out.resolve(), a.fitted.resolve()
    runtime('lora_function_install', 'dev-prompts.json')
    saved = finished([json.loads(x) for x in (fitted / 'events.jsonl').read_text().splitlines()], (fitted / 'status').read_text())
    fits = {}
    for arm in a.arms:
        blob = (fitted / (arm + '.stfn')).read_bytes()
        check(sha(blob) == saved[arm], arm)
        fits[arm] = fn.unpack(blob, SHAPES)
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
