"""Pick the updates step 2 will fit, among tested compact arms that keep 12 of the edit's 15 Hemlock repairs.
Fewest packed one-bit bytes, then most repairs kept, then most unrelated facts kept. Arms still tied are all chosen.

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
    table = [dict(arm=a, bytes=packed(*SETS[a]), sites=len(SETS[a][0])*len(SETS[a][1]), repairs_kept=arms[a]['repairs_kept'],
                  facts=arms[a]['facts'], families=SETS[a][0], layers=list(SETS[a][1])) for a in arms]

    def rank(x):
        return x['bytes'], -x['repairs_kept'], -x['facts']
    table.sort(key=lambda x: (rank(x), x['arm']))
    fit = [x for x in table if x['repairs_kept'] >= 12]
    print(json.dumps(dict(chosen=[x for x in fit if rank(x) == rank(fit[0])], table=table), indent=1))
