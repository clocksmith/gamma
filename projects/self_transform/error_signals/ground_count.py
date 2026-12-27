"""GROUND.md's free first count, on answers that exist. Prints counts and AUCs, never an id, a query or a thought. It runs no model.
usage: ground_count.py BOTH FAST KEY.jsonl DATABASES

BOTH and FAST are quick.py's folders of round 2's two arms, with answers.jsonl in the order asked and, for BOTH, private.jsonl with the thoughts. KEY and DATABASES are the grader's.
Every answer is marked again by the grader's own functions, and the totals have to be the published ones. So the grader's report isn't needed.
"""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SQL = HERE.parent/'lora_function/quick/sql'
sys.path[:0] = [str(SQL), str(HERE.parent/'house_rules')]
import grade
from g1_power import auc

FIRST, FEWEST, ENOUGH, RATE = 64, 6, .90, .0471  # what an hour can read, the page's limits, and the seconds a token that the G1 practice measured
PUBLISHED = dict(both=(104, 111), fast=(104, 112))  # RESULT2.md: right, and right under the loose grader
sha = lambda path: sha256(Path(path).read_bytes()).hexdigest()


def need(ok, why):
    if not ok:
        raise SystemExit(why)


def pins(name):
    return {b: a for a, b in (x.split() for x in (SQL/name).read_text().splitlines())}


def marked(rows, key, folder):
    """For each answer the grader's mark and the rows of the query that it marked, or None if none ran."""
    out = {}
    for r in rows:
        k = key[r['id']]
        file = folder/k['db_id']/f"{k['db_id']}.sqlite"
        mark = grade.mark(file, k['gold'], r['answer'])
        out[r['id']] = dict(mark, rows=grade.rows(file, mark['sql']) if mark['why'] in (None, 'other rows') else None)
    return out


def same(a, b):
    """Do two queries return the same rows? The order counts only if both ask for one. Nothing of the key is used."""
    if a['rows'] is None or b['rows'] is None:
        return False
    return a['rows'] == b['rows'] if all(grade.ORDER.search(x['sql']) for x in (a, b)) else Counter(a['rows']) == Counter(b['rows'])


def caught(score, wrong, budget):
    """How many wrong answers are among the `budget` highest scores. A tie at the cut counts as its expected share."""
    if not budget:
        return Fraction(0)
    cut = sorted(score, reverse=True)[budget - 1]
    above = [w for s, w in zip(score, wrong) if s > cut]
    tied = [w for s, w in zip(score, wrong) if s == cut]
    return sum(above) + Fraction((budget - len(above))*sum(tied), len(tied))


def count(rows, both, fast, key):
    """Eligible is an answer whose thought closed, that ended, and whose query ran and returned rows."""
    def split(wrong):
        mine = [r for r in rows if both[r['id']]['right'] != wrong]
        done = [r for r in mine if r['think']['closed'] and r['ended']]
        left = [r for r in done if both[r['id']]['rows']]
        out = dict(all=len(mine), thought_or_answer_unfinished=len(mine) - len(done), finished_but_fails=sum(both[r['id']]['rows'] is None for r in done),
                   finished_but_returns_nothing=sum(both[r['id']]['rows'] == [] for r in done), eligible=len(left), eligible_and_rows_differ_from_fast=sum(not same(both[r['id']], fast[r['id']]) for r in left))
        return left, out | (dict(eligible_and_right_under_the_loose_grader=sum(both[r['id']]['loose'] for r in left)) if wrong else {})
    (bad, wrong), (good, right) = split(True), split(False)
    flags, long = [True]*len(bad) + [False]*len(good), [r['think']['tokens'] for r in bad + good]
    differ = [not same(both[r['id']], fast[r['id']]) for r in bad + good]
    scores = dict(length_of_thought=long, rows_differ_from_fast=differ, rows_differ_then_length=list(zip(differ, long)))
    budget = len(flags)//4
    found = {k: caught(v, flags, budget) for k, v in scores.items()}
    tokens = sum(r['prompt_tokens'] + r['think']['tokens'] + r['answer_tokens'] for r in rows)
    held = Counter(key[r['id']]['db_id'] for r in bad)
    return dict(answers=len(rows), wrong=wrong, right=right, databases_of_eligible=len({key[r['id']]['db_id'] for r in bad + good}), most_eligible_wrong_in_one_database=max(held.values(), default=0),
                auc={k: round(auc(v, flags), 4) if bad and good else None for k, v in scores.items()},
                budget=budget, wrong_in_the_budget={k: round(float(v), 2) for k, v in found.items()}, room=round(float(min(budget, len(bad)) - max(found.values())), 2),
                tokens_at_least=tokens, minutes_at_least=round(tokens*RATE/60, 1))  # each question's whole prompt, without separators and a Yes or No question


def verdict(kept, first):
    if not kept:
        return 'gone: thoughts are missing'
    if min(first['wrong']['eligible'], first['right']['eligible']) < FEWEST:
        return 'gone: too few'
    if max(first['auc'].values()) >= ENOUGH:
        return 'gone: an ordinary signal already finds them'
    if first['room'] < 1:
        return 'gone: no room at the budget'
    return 'ground: one screen may be planned'


def main(both, fast, key, folder):
    graders, answers = pins('GRADER.sha256'), pins('ANSWERS2.sha256')
    need(sha(key) == graders['key.jsonl'] and sha(grade.__file__) == graders['grade.py'], 'another key or grader')
    runs = dict(both=both, fast=fast)
    for a, run in runs.items():
        need(sha(run/'answers.jsonl') == answers[f'quick-sql2/{a}/answers.jsonl'], f'{a}: not the answers whose hash was published')
    said = {a: grade.lines(run/'answers.jsonl') for a, run in runs.items()}
    key = {r['id']: r for r in grade.lines(key)}
    ids = [r['id'] for r in said['both']]
    need(ids == [r['id'] for r in said['fast']] and len(ids) == len(key) and set(ids) == set(key), 'other questions, or another order')
    grade.pinned(folder, {r['db_id'] for r in key.values()})
    marks = {a: marked(rows, key, folder) for a, rows in said.items()}
    for a, m in marks.items():
        need((sum(x['right'] for x in m.values()), sum(x['loose'] for x in m.values())) == PUBLISHED[a], f'{a}: the marks are not the published ones')
    file = both/'private.jsonl'
    texts = {r['id']: r['text'] for r in grade.lines(file)} if file.exists() else {}
    kept = all(r['think']['started'] and bool(texts.get(r['id'])) for r in said['both'])
    parts = {f'first_{FIRST}': count(said['both'][:FIRST], **marks, key=key), 'all': count(said['both'], **marks, key=key)}
    out = dict(a_thought_for_each_answer=kept, **parts, said=verdict(kept, parts[f'first_{FIRST}']))
    print(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
