"""Grade the installed files, apply FIT.md's replacement rule and show every request side by side.

The three files are fitted separately, so a repair one keeps and another loses is not evidence of what lost it.
An exact copy of the selected updates keeps the 12 repairs they keep. A lossy fit can also recover the other three.

python3 ladder.py PREDICTIONS_FOLDER DATA_FOLDER PART   (needs OUTPUTS-PART.sha256, written and pushed first. 4 is install01, 7 is install02)
"""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def decide(translation, function):
    """Each is (repairs kept, facts kept). Exact undo is already required of the whole run."""
    for name, a, b in (('nonlinear wins', function, translation), ('translation wins', translation, function)):
        if a[0] > b[0] and a[1] >= 14:
            return name
    return 'inconclusive'


def need(ok, reason):
    if not ok:
        raise SystemExit(reason)


def main(folder, data, part):
    locked = {name: digest for digest, name in (x.split() for x in (HERE / f'OUTPUTS-{part}.sha256').read_text().splitlines())}
    present = {p.name for p in folder.glob('*.predictions')} | {'status', 'events.jsonl'}
    need(locked.keys() == present, 'outputs differ from the lock')
    for name, digest in locked.items():
        need(sha256((folder / name).read_bytes()).hexdigest() == digest, 'not the locked file: ' + name)
    need((folder / 'status').read_text().strip() == '0', 'the run did not exit cleanly')
    events = [json.loads(x) for x in (folder / 'events.jsonl').read_text().splitlines()]
    stock = json.loads(next(x for x in (HERE.parent / 'inkling_warp_v14/receipts/replay.jsonl').read_text().splitlines()
                            if '"event": "start"' in x))
    arms = [e['arm'] for e in events if e['event'] == 'active']
    need(len(arms) == 3 and {a + '.predictions' for a in arms} == {n for n in locked if n.endswith('.predictions')}, 'arms')
    need([e['arm'] for e in events if e['event'] == 'closed'] == arms, 'an arm was not undone')
    need(events[-1]['event'] == 'complete' and all(events[-1][k] == stock[k] for k in ('fp32', 'bf16')), 'stock weights not restored')
    need({e['arm'] + '.predictions': e['sha'] for e in events if e['event'] == 'decode'}
         == {n: d for n, d in locked.items() if n.endswith('.predictions')}, 'answers do not match the run record')
    facts = {e['arm']: e['kept'] for e in events if e['event'] == 'active'}
    one, eight = 'constant-1', 'constant-8'
    winner = next(a for a in arms if a not in (one, eight))

    source = {k for k, v in json.loads((HERE.parent / 'inkling_warp_v14/receipts/direct_rank1.score.json').read_text())['items'].items()
              if v['pass_native']}
    split = json.loads((HERE / 'evidence/grade-2.json').read_text())['arms']['compact_v_core_coda']
    chosen = source - set(split['lost'])
    passed = {}
    for arm in arms:
        report = json.loads(subprocess.run(
            [sys.executable, '-B', str(HERE.parent / 'inkling_warp_v14/score.py'), str(data / 'dev-prompts.json'),
             str(data / 'dev-keys.json'), str(folder / (arm + '.predictions'))], check=True, capture_output=True, text=True).stdout)
        need(report['sha256']['predictions'] == locked[arm + '.predictions'], 'not the locked output')
        passed[arm] = {k for k, v in report['items'].items() if v['pass_native']}
    need(len(report['items']) == 16 and len(chosen) == 12, 'requests')
    kept = {a: (len(passed[a] & source), facts[a]) for a in arms}
    steps = {k: dict(full=k in source, selected=k in chosen | set(split['gained']),
                     **{a: k in passed[a] for a in (eight, one, winner)}) for k in sorted(report['items'])}
    print(json.dumps(dict(
        winner=winner, replacement=decide(kept[one], kept[winner]),
        arms={a: dict(solved=len(passed[a]), repairs_kept=kept[a][0], facts=kept[a][1], retained=len(passed[a] & chosen), selected=len(chosen),
                      recovered=sorted(passed[a] & source - chosen), gained=sorted(passed[a] - source)) for a in arms},
        only_nonlinear=sorted((passed[winner] - passed[one]) & source), only_translation=sorted((passed[one] - passed[winner]) & source),
        requests=steps), indent=1, sort_keys=True))


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
