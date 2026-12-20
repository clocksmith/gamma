"""Score locked predictions with ST14's grader and apply the plan's rule. Written before any split output was scored.

python3 grade.py PREDICTIONS_FOLDER DATA_FOLDER PART   (PART 1 is locate01, 2 is locate02. DATA_FOLDER comes from ../inkling_warp_v14/tasks.py)
"""
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BLOCKS = [f'{side}_{g}' for side in ('only', 'drop') for g in ('stem', 'core', 'coda')]
EXPECTED = {1: ['compact_' + x for x in ['all', *(f'{s}_{f}' for s in ('only', 'drop') for f in 'qkv'), *BLOCKS]]
            + ['public_' + x for x in ['no_attention', 'experts', 'head', 'no_head', 'no_experts', 'no_down', 'no_up', *BLOCKS]],
            2: ['compact_v_' + x for x in ('core', 'stem_core', 'core_coda', 'outer')]}
folder, data, part = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
locked = {}
for line in (HERE / f'OUTPUTS-{part}.sha256').read_text().splitlines():
    digest, name = line.split()
    if name.endswith('.predictions'):
        locked[Path(name).name] = digest
present, expected = {p.name for p in folder.glob('*.predictions')}, {x + '.predictions' for x in EXPECTED[part]}
if not expected == locked.keys() == present:
    raise SystemExit(f'outputs differ. Not locked: {sorted(expected ^ locked.keys())}. Not present: {sorted(expected ^ present)}')
# What each whole specialist solved in ST14, from its committed grades.
SOURCE = {side: {k for k, v in json.loads((HERE.parent / f'inkling_warp_v14/receipts/{name}.score.json').read_text())['items'].items()
                 if v['pass_native']} for side, name in (('compact', 'direct_rank1'), ('public', 'teacher'))}
arms = {}
for path in sorted(folder.glob('*.predictions')):
    out = subprocess.run([sys.executable, '-B', str(HERE.parent / 'inkling_warp_v14/score.py'), str(data / 'dev-prompts.json'),
                          str(data / 'dev-keys.json'), str(path)], check=True, capture_output=True, text=True).stdout
    report = json.loads(out)
    if report['sha256']['predictions'] != locked[path.name]:
        raise SystemExit('not the locked output: ' + path.name)
    passed = {k for k, v in report['items'].items() if v['pass_native']}
    source = SOURCE[path.stem.split('_')[0]]
    arms[path.stem] = dict(solved=len(passed), kept=len(passed & source), of=len(source), lost=sorted(source - passed),
                           gained=sorted(passed - source), parsed=report['totals']['native_grammar'],
                           translated=report['totals']['pass_alternate'])


def verdict(only, without, kept=''):
    """kept names the updates left on in the 'only' arm. With any left on, nothing is shown to work alone."""
    if only >= 12 and kept:
        return f'enough with {kept} on, ' + ('and needed' if without <= 3 else 'but another route remains')
    if only >= 12:
        return 'carries the skill' if without <= 3 else 'enough alone, but another route remains'
    short = f'enough with {kept} on' if kept else 'enough alone'
    return f'needed, not {short}' if without <= 3 else f'neither needed nor {short}'


def say(only, without, kept=''):
    a = arms[only]
    return f"{verdict(a['solved'], arms[without]['solved'], kept)}. Keeps {a['kept']} of the specialist's {a['of']} repairs"


rules = {}
for side, groups in (('compact', ('q', 'k', 'v', 'stem', 'core', 'coda')), ('public', ('stem', 'core', 'coda'))):
    for g in groups:
        if {f'{side}_only_{g}', f'{side}_drop_{g}'} <= arms.keys():
            rules[f'{side} {g}'] = say(f'{side}_only_{g}', f'{side}_drop_{g}',
                                         'attention output and head' if side == 'public' else '')
for name, only, without in (('public experts', 'public_experts', 'public_no_experts'), ('public head', 'public_head', 'public_no_head')):
    if {only, without} <= arms.keys():
        rules[name] = say(only, without)
if part == 2:
    rules['compact core values, among values'] = say('compact_v_core', 'compact_v_outer')
print(json.dumps(dict(arms=arms, rules=rules), indent=1, sort_keys=True))
