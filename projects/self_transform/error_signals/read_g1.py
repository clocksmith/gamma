"""Read a finished stage. usage: read_g1.py development DEV | read_g1.py lock DEV FRESH | read_g1.py fresh DEV FRESH

Each folder holds record.py's OUT, groups.json, runs.json and marks.json. `lock` comes before the fresh answers are marked: it refuses a folder
with marks, writes who will be reviewed to FRESH/lists.json and prints its hash. `fresh` stops unless it gets the same lists.
marks.json is grade.py's, with one arm called `written`. The rule is rule.py's and reads `verdict` alone. `new_databases` is the second reading:
the same answers, each scored by fits that saw no answer on its database. It decides nothing, and neither does anything else here.
"""
from hashlib import sha256
import json
import sys
from pathlib import Path

import numpy as np

from compare import auc, spread
from rule import SHARE, claim, gate, reviewed, strongest
import signals


def load(folder, marked=True):
    lines = lambda f: [json.loads(x) for x in (folder/f).read_text().splitlines()]
    receipt = json.loads((folder/'receipt.json').read_text())
    if any(sha256((folder/f).read_bytes()).hexdigest() != receipt[f.split('.')[0]] for f in ('answers.jsonl', 'records.jsonl', 'states.f16')):
        raise ValueError('not the files of the receipt')
    rows = lines('records.jsonl')
    if len(rows) != receipt['count'] or [(r['id'], r['answer']) for r in rows] != [(r['id'], r['answer']) for r in lines('answers.jsonl')]:
        raise ValueError('the marked answers are not the recorded ones')
    if not marked and (folder/'marks.json').exists():
        raise ValueError('these answers are marked already')
    ids, (groups, runs) = [r['id'] for r in rows], (json.loads((folder/f'{n}.json').read_text()) for n in ('groups', 'runs'))
    marks = json.loads((folder/'marks.json').read_text())['written'] if marked else dict.fromkeys(ids, False)
    if len(set(ids)) != len(ids) or not set(marks) == set(runs) == set(groups) == set(ids):
        raise ValueError('answers, marks, runs and groups differ')
    if any(marks[i] and any(runs[i]) for i in ids):
        raise ValueError('a query that fails or returns nothing is marked right')
    o, i = (np.array([f(r) for r in rows], float) for f in (signals.ordinary, signals.inner))
    if not np.isfinite(o).all() or not np.isfinite(i).all():
        raise ValueError('a signal that is not finite')
    return ids, signals.Rows(o, i, signals.states((folder/'states.f16').read_bytes(), len(rows)), np.array([f"{r['question']} ; {r['answer']}" for r in rows], object),
                             np.array([any(runs[i]) for i in ids]), np.array([not marks[i] for i in ids]), *(np.array([groups[i][n] for i in ids]) for n in (0, 1))), rows


def rivals(scores):
    return {k: v for k, v in scores.items() if k != 'new'}


def show(scores, ids, wrong, database, rival):
    of = lambda k, share: int((reviewed(scores[k], ids, share) & wrong).sum())
    return dict(databases_drawn_again=spread(scores['new'], scores[rival], wrong, database, SHARE), found={k: {str(b): of(k, b) for b in (.1, SHARE, .5)} for k in scores},
                auc={k: round(auc(v, wrong), 4) for k, v in scores.items()})


def new_databases(rows, ids):
    """The second reading. Every answer is scored by fits that saw no answer on its database, and a quarter is reviewed on each database, so only
    the order within a database counts. AUC is the mean over databases, as in the study that the forecast comes from. The rival is the strongest here,
    chosen on these answers themselves, which favours it."""
    scores, ids, places = signals.cross(rows, 'database'), np.array(ids), [np.flatnonzero(rows.database == d) for d in np.unique(rows.database)]
    found = {k: sum(int((reviewed(v[at], ids[at]) & rows.wrong[at]).sum()) for at in places) for k, v in scores.items()}
    mean = {k: round(float(np.mean([auc(v[at], rows.wrong[at]) for at in places if 0 < rows.wrong[at].sum() < len(at)])), 4) for k, v in scores.items()}
    rival = strongest(rivals(found))
    return dict(answers=len(rows), wrong=int(rows.wrong.sum()), rival_is=rival, lead=found['new'] - found[rival], found=found, auc=mean)


def develop(folder):
    """The gate on the development answers. It also names the rival that goes on to the fresh test beside `fitted` and `words`."""
    ids, dev, rows = load(folder)
    scores = signals.cross(dev)
    return ids, dev, rows, scores, gate(reviewed(scores['new'], ids), {k: reviewed(v, ids) for k, v in rivals(scores).items()}, dev.wrong)


def later(folders, marked):
    """The fresh answers, scored by what the development answers fixed, and whom each side would review."""
    seen, dev, _, _, verdict = develop(folders[0])
    ids, new, rows = load(folders[1], marked)
    if set(new.query) & set(dev.query) or not set(new.database) <= set(dev.database):
        raise ValueError('a key query on both sides, or a database without earlier answers')
    scores = signals.score(dev, new)
    picked = {k: reviewed(scores[k], ids) for k in dict.fromkeys(('new', verdict['rival_is'], 'fitted', 'words'))}
    return picked, [*seen, *ids], dev + new, ids, new, rows, scores


def listed(picked, ids):
    return {k: sorted(i for i, r in zip(ids, v) if r) for k, v in picked.items()}


def lock(folders):
    picked, _, _, ids, *_ = later(folders, False)
    text = json.dumps(listed(picked, ids))
    with (folders[1]/'lists.json').open('x') as f:
        f.write(text)
    return sha256(text.encode()).hexdigest()


def stage(name, folders):
    if name == 'development':
        ids, new, rows, scores, verdict = develop(folders[0])
        every, both = ids, new
    else:
        picked, every, both, ids, new, rows, scores = later(folders, True)
        if listed(picked, ids) != json.loads((folders[1]/'lists.json').read_text()):
            raise ValueError('not the lists that were locked')
        verdict = claim(picked['new'], rivals(picked), new.wrong, new.database, new.query)
    return dict(stage=name, verdict=verdict, beside=show(scores, ids, new.wrong, new.database, verdict['rival_is']), fail_or_empty=int(new.dead.sum()), new_databases=new_databases(both, every),
                cost={k: sum(r[k] for r in rows) for k in ('steps', 'read_alone', 'asked')})


if __name__ == '__main__':
    what, *where = sys.argv[1:]
    where = [Path(x) for x in where]
    print(lock(where) if what == 'lock' else json.dumps(stage(what, where), indent=1))
