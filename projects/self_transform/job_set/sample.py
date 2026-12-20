"""Draw new items for the 40 helper-screen jobs. Every item is new, distinct and answered alike by both solvers."""
import argparse
import json
from pathlib import Path
import random
import sys

from check import load

HERE = Path(__file__).resolve().parent
SCREEN = HERE.parent/'helper_screen'
sys.path.insert(0, str(SCREEN))
from common import compact  # noqa: E402


def jobs():
    return [j for s in 'ab' for j in json.loads((SCREEN/'evidence'/s/'authored.json').read_text())['jobs']]


def sample(job, seed, count, used=()):
    """`used` holds item texts that must not come back, beyond the screen's own twelve."""
    make, second = load(HERE/'makers'/f"{job['id']}.py"), load(HERE/'solvers'/f"{job['id']}.py")
    rng = random.Random(f"{seed} {job['id']}")
    taken, rows = {i['text'] for i in job['items']} | set(used), []
    for _ in range(200 * count + 6000):
        if len(rows) == count:
            return rows
        text = make.make(rng)
        if text in taken:
            continue
        taken.add(text)
        answer = make.solve(text)
        if answer != second.solve(text):
            raise ValueError(f"solvers disagree on {job['id']}: {text}")
        rows.append(dict(id=f"{job['id']}-{seed}-{len(rows) + 1:03d}", options=job['options'], rule=job['rule'],
                         item=text, answer=answer))
    raise ValueError(f"{job['id']} ran out of new items after {len(rows)}")


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path, help='new folder for requests.jsonl and key.json')
    p.add_argument('--seed', required=True, help='letters and digits; choose the test seed after the method is frozen')
    p.add_argument('--count', type=int, required=True, help='items for each job')
    p.add_argument('--avoid', type=Path, nargs='*', default=[], help='earlier requests.jsonl files')
    p.add_argument('--jobs', nargs='*', help='job ids; all forty by default')
    args = p.parse_args()
    used = [json.loads(line)['item'] for file in args.avoid for line in file.read_text().splitlines()]
    rows = [r for j in jobs() if not args.jobs or j['id'] in args.jobs for r in sample(j, args.seed, args.count, used)]
    rows.sort(key=lambda r: (int(r['id'].rsplit('-', 1)[1]), r['id']))
    args.output.mkdir(parents=True)
    with (args.output/'requests.jsonl').open('x') as file:
        for r in rows:
            file.write(compact({k: r[k] for k in ('id', 'options', 'rule', 'item')}))
    (args.output/'key.json').write_text(json.dumps({r['id']: r['answer'] for r in rows}, indent=1, sort_keys=True) + '\n')
    print(len(rows), 'items')
