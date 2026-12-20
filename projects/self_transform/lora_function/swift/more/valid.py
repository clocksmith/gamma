"""Whether a run counts, checked apart from its verdict. usage: valid.py RUN_FOLDER SETTINGS.json REQUESTS.jsonl

The plan's condition: the first cap and the first push, run live on the first batch, match the offline reading on every
question; and every stock thought, read again at full length, gives stock's own choice, once per question.
A push that would skip a thought at some opening leaves the comparison (grade.py drops it), so its live check is not needed.
Prints what it found and exits 1 if the run does not count, whatever grade.py says.
"""
import json
from pathlib import Path
import sys


def lines(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def check(run, settings, requests, batch=12):
    run, tuned = Path(run), json.loads(Path(settings).read_text())
    ids = [r['id'] for r in lines(requests)]
    named = [f"cap-{tuned['caps'][0]}", f"push-{tuned['pushes'][0]}"]
    live = {r['rival']: r for r in lines(run/'live'/'checks.jsonl')}
    reread = lines(run/'rivals'/'checks.jsonl')
    flips = {n: sum(bool(r.get('opening_flip')) for r in lines(run/'rivals'/(n + '.jsonl'))) for n in named if n.startswith('push-')}
    named = [n for n in named if not flips.get(n)]
    found = dict(dropped={n: k for n, k in flips.items() if k},
        live={n: (live[n]['same'], live[n]['of']) if n in live else None for n in named},
        reread=dict(rows=len(reread), unique=len({r['id'] for r in reread}), same=sum(r['same'] is True for r in reread),
                    ids_match=sorted(r['id'] for r in reread) == sorted(ids)))
    ok = (set(named) <= set(live) and all(found['live'][n] == (min(batch, len(ids)),) * 2 for n in named)
          and found['reread'] == dict(rows=len(ids), unique=len(ids), same=len(ids), ids_match=True))
    return ok, found


if __name__ == '__main__':
    ok, found = check(*sys.argv[1:4])
    print(json.dumps(dict(counts=ok, **found)))
    sys.exit(0 if ok else 1)
