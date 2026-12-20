"""Give each one-bit file the full strength of the change it copies. Codes, curves and sizes stay as fitted.

Least squares shrinks a rough copy: it lowers the error by making the change weaker. ST15's 496-byte edit matched
strength instead and kept its skill at the same error. One gain per matrix, set on the 12 fitting requests only.
"""
import argparse
import json
from pathlib import Path

from fit import check, emit, installed, load, mean, runtime, sha
from common import SHAPES
from install import finished
import functions as fn

p = argparse.ArgumentParser()
p.add_argument('located', type=Path)
p.add_argument('packet', type=Path)
p.add_argument('library', type=Path)
p.add_argument('fitted', type=Path)
p.add_argument('out', type=Path)
a = p.parse_args()
runtime('lora_function_rescale', 'recorded layer changes')
before = [json.loads(x) for x in (a.fitted / 'events.jsonl').read_text().splitlines()]
saved = finished(before, (a.fitted / 'status').read_text())
winner = next(e['name'] for e in before if e['event'] == 'winner' and e['bits'] == 1)
events = [json.loads(x) for x in (a.located / 'events.jsonl').read_text().splitlines()]
hashes = {(e['split'], e['site']): e['sha'] for e in events if e['event'] == 'target'}
sites = load(a.located, hashes, range(6, 24), [2], a.packet.read_bytes(), a.library)


def strength(kept):
    """Size of the installed change at each matrix, as a share of the size it should have."""
    shape = fn.FUNCTIONS[kept['name']][0]
    out = {}
    for i, gain in kept['gains'].items():
        s, (k, c) = sites[i], kept['curve'][i % 4]
        w = s['w'].clone()
        fn.apply(w, lambda z, k=k, c=c: shape(z, k, c), *kept['factors'][i % 4], gain, kept['sigma'][i], 1)
        x, y = s['train']
        out[i] = float((x @ (w - s['w']).T).norm() / y.norm())
    return out


files = {}
for name, bits in (('constant', 1), (winner, 1), ('constant', 8)):
    old = (a.fitted / f'{name}-{bits}.stfn').read_bytes()
    check(sha(old) == saved[f'{name}-{bits}'], name)
    kept = fn.unpack(old, SHAPES)
    had = strength(kept)
    kept['gains'] = {i: g / had[i] for i, g in kept['gains'].items()}
    blob = fn.pack(*(kept[k] for k in ('name', 'bits', 'factors', 'curve', 'gains', 'sigma')))
    check(len(blob) == len(old), 'size')
    files[name, bits] = kept = fn.unpack(blob, SHAPES)
    now = strength(kept)
    check(all(abs(v - 1) < .01 for v in now.values()), 'strength')
    (a.out / f'{name}-{bits}.stfn').write_bytes(blob)
    emit(event='saved', name=name, bits=bits, bytes=len(blob), sha=sha(blob), strength_before=mean(had), strength=mean(now))
for bits, name in ((1, winner), (8, 'constant')):
    emit(event='winner', name=name, bits=bits)
for (name, bits), kept in files.items():
    emit(event='scored', name=name, bits=bits, error=mean(installed(sites, kept, 'validation')))
emit(event='complete', fits=len(files))
