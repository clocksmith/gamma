"""Score locked predictions with ST14's grader and apply the plan's rule. Written before any split output was scored.

python3 grade.py PREDICTIONS_FOLDER DATA_FOLDER   (DATA_FOLDER comes from ../inkling_warp_v14/tasks.py)
"""
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
folder, data = Path(sys.argv[1]), Path(sys.argv[2])
locked = {}
for line in (HERE / 'OUTPUTS-1.sha256').read_text().splitlines():
    digest, name = line.split()
    locked[name] = digest
arms = {}
for path in sorted(folder.glob('*.predictions')):
    out = subprocess.run([sys.executable, '-B', str(HERE.parent / 'inkling_warp_v14/score.py'), str(data / 'dev-prompts.json'),
                          str(data / 'dev-keys.json'), str(path)], check=True, capture_output=True, text=True).stdout
    report = json.loads(out)
    if report['sha256']['predictions'] != locked[path.name]:
        raise SystemExit('not the locked output: ' + path.name)
    arms[path.stem] = dict(solved=report['totals']['pass_native'], parsed=report['totals']['native_grammar'],
                           translated=report['totals']['pass_alternate'],
                           passed=sorted(k for k, v in report['items'].items() if v['pass_native']))


def verdict(only, without, kept=''):
    """kept names the updates left on in the 'only' arm. With any left on, nothing is shown to work alone."""
    if only >= 12 and kept:
        return f'enough with {kept} on, ' + ('and needed' if without <= 3 else 'but another route remains')
    if only >= 12:
        return 'carries the skill' if without <= 3 else 'enough alone, but another route remains'
    short = f'enough with {kept} on' if kept else 'enough alone'
    return f'needed, not {short}' if without <= 3 else f'neither needed nor {short}'


rules = {}
for side, groups in (('compact', ('q', 'k', 'v', 'stem', 'core', 'coda')), ('public', ('stem', 'core', 'coda'))):
    for g in groups:
        if {f'{side}_only_{g}', f'{side}_drop_{g}'} <= arms.keys():
            rules[f'{side} {g}'] = verdict(arms[f'{side}_only_{g}']['solved'], arms[f'{side}_drop_{g}']['solved'],
                                          'attention output and head' if side == 'public' else '')
for name, only, without in (('public experts', 'public_experts', 'public_no_experts'), ('public head', 'public_head', 'public_no_head')):
    if {only, without} <= arms.keys():
        rules[name] = verdict(arms[only]['solved'], arms[without]['solved'])
print(json.dumps(dict(arms=arms, rules=rules), indent=1, sort_keys=True))
