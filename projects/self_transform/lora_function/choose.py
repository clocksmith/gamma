"""Pick the updates step 2 will fit: fewest packed one-bit bytes among tested compact arms that keep 12 of the edit's repairs.

python3 choose.py GRADE-1.json GRADE-2.json
"""
import json
from pathlib import Path
import sys

ROWS = {'q': 3072, 'k': 1024, 'v': 1024}
LAYERS = {'stem': range(6), 'core': range(6, 18), 'coda': range(18, 24)}
EVERY = range(24)


def without(b):
    return [i for i in EVERY if i not in LAYERS[b]]


SETS = {'all': ('qkv', EVERY), 'v_core': ('v', LAYERS['core']), 'v_stem_core': ('v', range(18)),
        'v_core_coda': ('v', range(6, 24)), 'v_outer': ('v', without('core')),
        **{'only_' + f: (f, EVERY) for f in 'qkv'}, **{'drop_' + f: ('qkv'.replace(f, ''), EVERY) for f in 'qkv'},
        **{'only_' + b: ('qkv', LAYERS[b]) for b in LAYERS}, **{'drop_' + b: ('qkv', without(b)) for b in LAYERS}}


def packed(families, layers, bits=1):
    """The size functions.pack() writes: header, curve and codes per family, two floats per matrix, checksum."""
    return 12 + sum(8 + ROWS[f]*bits//8 + 2304*bits//8 for f in families) + 8*len(families)*len(layers) + 32


if __name__ == '__main__':
    arms = {}
    for path in sys.argv[1:3]:
        arms |= {k.removeprefix('compact_'): v for k, v in json.loads(Path(path).read_text())['arms'].items() if k.startswith('compact_')}
    if arms.keys() != SETS.keys():
        raise SystemExit(f'need every tested compact arm: {sorted(arms.keys() ^ SETS.keys())}')
    table = sorted((packed(*SETS[a]), -arms[a]['kept'], a) for a in arms)
    fit = [(size, -kept, a) for size, kept, a in table if -kept >= 12]
    print(json.dumps(dict(table=[dict(arm=a, bytes=size, sites=len(SETS[a][0])*len(SETS[a][1]), kept=-kept) for size, kept, a in table],
                          chosen=fit[0][2] if fit else None, families=SETS[fit[0][2]][0] if fit else None,
                          layers=list(SETS[fit[0][2]][1]) if fit else None), indent=1))
