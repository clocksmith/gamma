"""G1-SCREEN.md's step 0, on answers that exist. Prints counts and AUCs, never an id, an answer or a thought.
usage: g1_count.py AUTHOR KEY.json ONCE THINKS HASHES

AUTHOR holds desk.py. ONCE is quick.py's folder with short_shown and facts, THINKS the one with the two arms that think, as step-1/NAME each.
HASHES is the published file with the hashes of all four arms' answers. It runs no model.
"""
import json
from pathlib import Path
import sys

from g1_power import auc
from read import hashes, marked, need, sha

HERE = Path(__file__).resolve().parent
ARMS, FEWEST, ENOUGH = ('short_shown_thinks', 'rules_shown_thinks'), 6, .90  # the first arm wins a tie
lines = lambda path: [json.loads(x) for x in path.read_text().splitlines()]


def load(run, arm, ids, pinned):
    file = run/arm/'answers.jsonl'
    need(pinned[f'{run.parent.name}/{run.name}/{arm}'] == sha(file), f'{arm}: not the answers whose hash was published')
    rows = {r['id']: r for r in lines(file)}
    need(set(rows) == ids, f'{arm}: other messages')
    return rows


def kept(run, arm, rows):
    """Is there a text for every one of these thoughts?"""
    file = run/arm/'private.jsonl'
    texts = {r['id']: r['text'] for r in lines(file)} if file.exists() else {}
    return all(texts.get(i) for i, r in rows.items() if r['think']['tokens'])


def main(author, key, once, thinks, published):
    sys.path.insert(0, str(author))
    import desk
    made, pinned = hashes(HERE/'MADE.sha256'), hashes(published)
    need(sha(key) == made['key.json'] and sha(author/'desk.py') == made['author/desk.py'], 'another key or judge')
    key = json.loads(key.read_text())
    ids = {f'desk-{i:03}' for i in range(32)}
    said = lambda arm, rows: {i: marked(desk, arm, r['answer']) for i, r in rows.items()}
    plain, program = (said(a, load(once, a, ids, pinned)) for a in ('short_shown', 'facts'))
    arms = {a: load(thinks, a, ids, pinned) for a in ARMS}
    told = {a: said(a, rows) for a, rows in arms.items()}
    right = {a: sum(told[a][i] == key[i] for i in ids) for a in ARMS}
    bar = max(ARMS, key=right.get)
    rows, mine = arms[bar], told[bar]
    done = sorted(i for i in ids if rows[i]['think']['closed'] and rows[i]['ended'])
    wrong = [mine[i] != key[i] for i in done]
    bad, good = sum(wrong), len(done) - sum(wrong)
    differs = lambda other: [mine[i] is None or mine[i] != other[i] for i in done]
    split = lambda flags: dict(wrong=sum(f and w for f, w in zip(flags, wrong)), right=sum(f and not w for f, w in zip(flags, wrong)))
    scores = dict(length_of_thought=[rows[i]['think']['tokens'] for i in done], differs_from_short_shown=differs(plain))
    found = {k: round(auc(v, wrong), 4) if bad and good else None for k, v in scores.items()}
    few, whole = min(bad, good) < FEWEST, kept(thinks, bar, {i: rows[i] for i in done})
    easy = any(v is not None and v >= ENOUGH for v in found.values())
    out = dict(right_of_32=right, bar=bar, finished=len(done), finished_right=good, finished_wrong=bad,
               unfinished=dict(right=right[bar] - good, wrong=32 - len(done) - right[bar] + good), never_thought=sum(not r['think']['started'] for r in rows.values()),
               auc=found, differs_from_facts_and_code=split(differs(program)), finished_thoughts_kept=whole,
               tokens_at_least=sum(rows[i]['prompt_tokens'] + rows[i]['think']['tokens'] + rows[i]['answer_tokens'] for i in done),  # without separators and the Yes or No question. g1_read.py counts all
               said='dead: too few' if few else 'dead: an ordinary signal already finds them' if easy else 'go on to step 1' if whole else 'stopped: the thoughts were not kept')
    print(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
