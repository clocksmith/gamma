"""Bits a number saved by knowing where a direction's energy lies. The profile over 40 bands is learned on odd blocks and charged on even ones, and the reverse, so noise reads as zero or less. usage: own_read.py OUT.npz OUT.json"""
import json, sys
import numpy as np
z = np.load(sys.argv[1]); turn = json.load(open(sys.argv[2])); names = list(dict.fromkeys(k.split('|')[0] for k in z.files)); kinds = 'qkvor'; keys = [k for k in dict.fromkeys(k.split('|')[3] for k in z.files) if 'plain' not in k]


has = lambda name, s: any(k.startswith(f'{name}|') and k.split('|')[2] == s for k in z.files)


def bands(n): return np.unique(np.concatenate([[0, 1, 2, 4, 8, 16, 32, 64], np.linspace(64, n, 33).astype(int)]))


def saved(name, s, key, planted=False):
    x = {p: np.concatenate([z[f'{name}|{b}|{s}|{key}'] for b in range(24) if b % 2 == p and f'{name}|{b}|{s}|{key}' in z.files]) for p in (0, 1)}
    if planted: n = x[0].shape[1]; tilt = np.where(np.arange(n) < n//2, 1.2, .8); x = {p: v*tilt for p, v in x.items()}  # half the directions hold 1.5 times the energy of the rest
    e = bands(x[0].shape[1]); bits = []
    for p in (0, 1):
        var = np.repeat(np.maximum(np.add.reduceat(x[1-p].mean(0), e[:-1])/np.diff(e), 1e-3), np.diff(e)); bits.append(-.5*np.log2(var).mean()-.5*np.log2(np.e)*((x[p]/var).mean()-x[p].mean()))
    return float(np.mean(bits))


def coordinate(name, s, side):
    """The rival that needs no weights: one variance a coordinate, learned from the other blocks (all sites that share the space), pulled halfway to 1."""
    out = []
    for p in (0, 1):
        pool = np.concatenate([z[f'{name}|{b}|{q}|{side} plain'] for b in range(24) if b % 2 != p for q in (kinds if side == 'd' else s) if f'{name}|{b}|{q}|{side} plain' in z.files]); x = np.concatenate([z[f'{name}|{b}|{s}|{side} plain'] for b in range(24) if b % 2 == p and f'{name}|{b}|{s}|{side} plain' in z.files])
        k = 20; var = (pool.sum(0)+k)/(len(pool)+k); var /= var.mean(); out.append(-.5*np.log2(var).mean()-.5*np.log2(np.e)*((x/var).mean()-x.mean()))
    return float(np.mean(out))


print('bits a number saved, of the 4 that r2b4 spends. A site that the adapter leaves alone is skipped')
for name in names:
    print(name)
    for key in keys: print(f'  {key:10s}', ' '.join(f'{s} {saved(name, s, key):+.3f}' for s in kinds if has(name, s)))
    for side in 'dh': print(f'  {side} coordinate', ' '.join(f'{s} {coordinate(name, s, side):+.3f}' for s in kinds if has(name, s)))
print('planted: half the random directions hold 1.5 times the energy, worth %.3f bits:' % (-.25*np.log2(1.2*.8)), ' '.join(f"{s} {saved(names[0], s, 'd random', True):+.3f}" for s in kinds))
print('left out by r2b4, then more held by: turn, turn with shuffled weights, one more plain direction (percent of the change)')
for name in names: print(' ', name, ' '.join('%s %s' % (s, '/'.join('%.2f' % (100*np.mean([v[i] for k, v in turn.items() if k.split('|')[0] == name and k.endswith('|'+s)])) for i in range(4))) for s in kinds if has(name, s)))
