"""Grade the ten locked fold runs and apply FOLD.md's rule. Written before any answer was seen.

python3 fold_grade.py RUN_FOLDER DATA_FOLDER   (needs OUTPUTS-8.sha256, written and pushed first)
"""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ST14 = HERE.parent / 'inkling_warp_v14'
ARMS = ('plain', 'linear', 'fold', 'scrambled', 'local')


def decide(kept, facts):
    """Both map an arm to its two runs."""
    total = {a: sum(v) for a, v in kept.items()}
    if min(kept['plain']) >= 13:
        return 'inconclusive, translation left no room'
    if total['plain'] >= total['fold']:
        return 'translation is enough'
    ahead = all(total['fold'] - total[a] >= 4 for a in ARMS if a != 'fold')
    both = all(x > y for x, y in zip(kept['fold'], kept['plain'], strict=True))
    return 'the fold leads' if ahead and both and min(facts['fold']) >= 14 else 'inconclusive'


def need(ok, reason):
    if not ok:
        raise SystemExit(reason)


def main(folder, data):
    locked = {name: digest for digest, name in (x.split() for x in (HERE / 'OUTPUTS-8.sha256').read_text().splitlines())}
    names = [f'{a}-{o}' for o in 'ab' for a in ARMS]
    need(locked.keys() == {'status', 'events.jsonl'} | {n + x for n in names for x in ('.predictions', '.stfl')}, 'lock')
    for name, digest in locked.items():
        need(sha256((folder / name).read_bytes()).hexdigest() == digest, 'not the locked file: ' + name)
    need((folder / 'status').read_text().strip() == '0', 'the run did not exit cleanly')
    events = [json.loads(x) for x in (folder / 'events.jsonl').read_text().splitlines()]
    stock = json.loads(next(x for x in (ST14 / 'receipts/replay.jsonl').read_text().splitlines() if '"event": "start"' in x))
    need(events[-1]['event'] == 'complete' and all(events[-1][k] == stock[k] for k in ('fp32', 'bf16')), 'stock weights')
    by = {kind: {e['arm']: e for e in events if e['event'] == kind} for kind in ('active', 'decode', 'selected', 'restored')}
    need(all(list(v) == names for v in by.values()), 'arms')
    need(all(by['selected'][n]['bytes'] == 612 and by['selected'][n]['sha'] == locked[n + '.stfl'] for n in names), 'files')
    source = {k for k, v in json.loads((ST14 / 'receipts/direct_rank1.score.json').read_text())['items'].items() if v['pass_native']}
    need(len(source) == 15, 'source')
    runs = {}
    for n in names:
        report = json.loads(subprocess.run(
            [sys.executable, '-B', str(ST14 / 'score.py'), str(data / 'dev-prompts.json'), str(data / 'dev-keys.json'),
             str(folder / (n + '.predictions'))], check=True, capture_output=True, text=True).stdout)
        need(report['sha256']['predictions'] == locked[n + '.predictions'] == by['decode'][n]['sha'], 'answers')
        passed = {k for k, v in report['items'].items() if v['pass_native']}
        runs[n] = dict(repairs_kept=len(passed & source), solved=len(passed), facts=by['active'][n]['kept'], passed=sorted(passed),
                       step=by['selected'][n]['step'], validation=by['selected'][n]['loss'])
    kept, facts = ({a: [runs[f'{a}-{o}'][k] for o in 'ab'] for a in ARMS} for k in ('repairs_kept', 'facts'))
    print(json.dumps(dict(verdict=decide(kept, facts), total={a: sum(v) for a, v in kept.items()}, kept=kept, facts=facts, runs=runs),
                     indent=1, sort_keys=True))


if __name__ == '__main__':
    fine = {a: [15, 15] for a in ARMS}
    base = {a: [6, 7] for a in ARMS}
    assert decide({**base, 'fold': [9, 9]}, fine) == 'the fold leads'
    assert decide({**base, 'fold': [10, 7]}, fine) == decide({**base, 'fold': [8, 8]}, fine) == 'inconclusive'
    assert decide({**base, 'fold': [9, 9], 'linear': [8, 8]}, fine) == decide({**base, 'fold': [9, 9]}, {**fine, 'fold': [13, 15]}) == 'inconclusive'
    assert decide(base, fine) == 'translation is enough' and decide({**base, 'plain': [13, 14], 'fold': [15, 15]}, fine)[:12] == 'inconclusive'
    main(Path(sys.argv[1]), Path(sys.argv[2]))
