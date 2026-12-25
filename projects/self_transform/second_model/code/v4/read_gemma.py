"""What Gemma's answers show. usage: read_gemma.py FIRST GEMMA PUBLISHED.json

FIRST is G1's development folder. GEMMA holds gemma.py's answers.jsonl, records.jsonl and receipt.json, pairs.json from version 3's pairs.py and
marks.json from grade.py with one arm called `gemma`. PUBLISHED is G1's evidence/development.json: `words` has to find as many as published.
It uses version 3's twice.py for every score and sides.py for the rule. The rule reads `verdict` alone. No fit sees an answer on the scored
answer's database.
"""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import numpy as np
from sklearn.metrics import roc_auc_score

sys.path.append(str(Path(__file__).resolve().parents[1]/'v3'))
import read_g1  # noqa: E402
import rule  # noqa: E402
import sides  # noqa: E402
import signals  # noqa: E402
import twice  # noqa: E402

STRONGER = {(1, 1): .98, (1, 0): .88, (0, 1): .88, (0, 0): .65}  # a decider that mends about 80% and spoils about 5%, from odds.py's hardness


def replies(folder, ids, dead):
    """Gemma's answers in the order of `ids`: the six columns that twice.py wants, Gemma's own columns, the records and the marks."""
    lines = lambda f: [json.loads(x) for x in (folder/f).read_text().splitlines()]
    receipt = json.loads((folder/'receipt.json').read_text())
    if any(sha256((folder/f).read_bytes()).hexdigest() != receipt[f.split('.')[0]] for f in ('answers.jsonl', 'records.jsonl')):
        raise ValueError('not the files of the receipt')
    rows, pairs, marks = lines('records.jsonl'), json.loads((folder/'pairs.json').read_text()), json.loads((folder/'marks.json').read_text())['gemma']
    by = {r['id']: r for r in rows}
    if len(rows) != receipt['count'] or [(r['id'], r['answer']) for r in rows] != [(r['id'], r['answer']) for r in lines('answers.jsonl')]:
        raise ValueError('the marked answers are not the recorded ones')
    if len(by) != len(rows) or not set(ids) == set(by) == set(pairs) == set(marks):
        raise ValueError("Gemma's answers are for other questions")
    fails, nothing, same, loose = np.array([pairs[i] for i in ids], bool).T
    right, gone, rows = np.array([marks[i] for i in ids]), fails | nothing, [by[i] for i in ids]
    if (loose & (dead | gone)).any() or (same & ~loose).any() or (right & gone).any():
        raise ValueError('pairs, runs and marks contradict each other')
    known = [r['logp'] for r in rows if r['logp']]
    usual = np.median([[f(x) for f in (np.mean, np.sum, np.min)] for x in known], axis=0) if known else np.zeros(3)  # for an answer without scores of its own
    scores = np.array([[f(r['logp']) for f in (np.mean, np.sum, np.min)] if r['logp'] else usual for r in rows])
    shape = np.array([[np.log1p(r['tokens']), float(r['ended']), *(len(re.findall(p, r['answer'].lower())) for p in signals.SHAPE)] for r in rows], float)
    return np.column_stack([same, loose, gone, scores]).astype(float), np.column_stack([scores, shape]), rows, right, receipt


def own_doubt(rows):
    """How Gemma would doubt its own answers if Inkling weren't there: the scores and the shape of its query, and the words of question and query."""
    out = np.empty(len(rows))
    for a, b in signals.parts(rows, 'database', 10):
        old, new = rows.at(a), rows.at(b)
        old = old.at(np.flatnonzero(~old.dead))
        words = signals.probe(signals.Words, old, new, 'database')
        out[b] = signals.fit(np.column_stack([old.ordinary, words[0]]), old.wrong, old.database).predict_proba(np.column_stack([new.ordinary, words[1]]))[:, 1]
    return out


def measured(inkling, gemma, dead, gone, same, loose, where):
    """The counts that decide nothing. `where` picks the requests."""
    count = lambda x: int((x & where).sum())
    both = ~inkling & ~gemma
    return dict(requests=int(where.sum()), inkling_right=count(inkling), gemma_right=count(gemma), both_right=count(inkling & gemma), repaired=count(~inkling & gemma), of_inklings_wrong=count(~inkling),
                spoiled=count(inkling & ~gemma), of_inklings_right=count(inkling),
                both_wrong=dict(all=count(both), same_rows=count(both & same), same_rows_in_another_order=count(both & loose & ~same), other_rows=count(both & ~loose & ~dead & ~gone), one_or_both_fail=count(both & (dead | gone))),
                same_rows=count(same), differ_where_inkling_runs=dict(wrong=count(~inkling & ~dead & ~same), of_wrong=count(~inkling & ~dead), right=count(inkling & ~same), of_right=count(inkling)))


def price(receipt):
    """What Gemma's answers cost, (tokens, seconds), as measured. A token read together with others counts a seventh of one written, as everywhere here.
    What Ollama still knew was not read again. If it doesn't say how much that was, all of it counts."""
    return receipt['written'] + sides.c.CHEAP*(receipt['read'] - (receipt['cached'] or 0)), receipt['seconds_a_question']*receipt['count']


def auc(score, wrong, where):
    return round(float(roc_auc_score(wrong[where], score[where])), 3) if len(set(wrong[where])) == 2 else None


def free(q, records, receipt, quarter):
    """More counts that decide nothing."""
    inkling, gemma, takes = q['inkling'], q['gemma'], sides.takes(q)
    count = lambda x: int(x.sum())
    share = lambda x, of: round(float(x[of].mean()), 3) if of.any() else None
    inside, outside = share(~gemma, inkling & quarter), share(~gemma, inkling & ~quarter)
    cut = np.array([not r['ended'] for r in records])
    swapped = lambda where: dict(taken=count(takes & where), repaired=count(takes & where & ~inkling & gemma), spoiled=count(takes & where & inkling & ~gemma))
    return dict(
        spoiled_share=dict(in_the_doubtful_quarter=inside, elsewhere=outside, factor=round(inside/outside, 2) if inside is not None and outside else None, taken_before_as=2.8),
        repaired_among_inklings_failed_queries=dict(failed=count(q['dead']), repaired=count(q['dead'] & gemma)),
        where_the_likelier_answer_is_gemmas=dict(all=swapped(np.ones(len(cut), bool)), without_failed_queries=swapped(~q['dead'] & ~q['gemma_dead'])),
        auc_without_failed_queries=dict(inklings_mistakes=dict(words=auc(q['words'], ~inkling, ~q['dead']), with_gemma=auc(q['p'], ~inkling, ~q['dead'])),
                                        gemmas_mistakes=dict(with_inkling=auc(q['p_gemma'], ~gemma, ~q['gemma_dead']), alone=auc(q['own'], ~gemma, ~q['gemma_dead']))),
        cut_at_the_cap=dict(answers=count(cut), right=count(cut & gemma)), hidden_tokens=dict(all=receipt['hidden'], most_in_one_answer=max(r['hidden'] for r in records)), answers_without_scores=receipt['without_scores'])


def read(first, folder, published):
    ids, rows, _ = read_g1.load(first)
    wide = rows.ordinary.shape[1]
    extra, own, records, gemma, receipt = replies(folder, ids, rows.dead)
    same, loose, gone = extra[:, :3].astype(bool).T
    inkling, databases = ~rows.wrong, len(set(rows.database))
    if (same & (gemma != inkling)).any():
        raise ValueError('two queries with the same rows have different marks')
    rows.ordinary = np.hstack([rows.ordinary, extra])
    other = replace(rows, wrong=~gemma, dead=gone)
    scores = twice.cross(rows, 'database', wide)
    by = twice.each(scores, ids, rows)
    if by['words'] != published['new_databases']['found']['words']:
        raise ValueError(f"`words` finds {by['words']}, and G1 published {published['new_databases']['found']['words']}")
    chance = lambda x, off: np.where(off, 1., x - 1e6*off)
    alone = replace(other, ordinary=own, words=np.array([f"{q.split(' ; ')[0]} ; {r['answer']}" for q, r in zip(rows.words, records)], object))
    # `differ` counts the order of rows too: a key that sorts gives the two orders different marks, and nobody but the grader sees whether it sorts
    q = dict(inkling=inkling, gemma=gemma, dead=rows.dead, gemma_dead=gone, differ=~same, words=scores['words'], new_list=scores['twice'], p=chance(scores['twice'], rows.dead),
             p_gemma=chance(twice.cross(other, 'database', wide)['twice'], gone), own=own_doubt(alone) + 1e6*gone)
    one, quarter = twice.found(scores, ids, rows.wrong), sides.top(scores['words'], round(sides.SHARE*len(ids)))
    rival = rule.strongest(twice.rivals(one), 'words')
    paid, live = price(receipt), quarter & ~rows.dead
    told = sides.verdict(q, databases, gemma=paid)
    names = {'twice': 'words and agreement with Gemma', "words and the second answer's scores, rows not compared": "words and Gemma's scores, rows not compared"}
    return dict(verdict=told, beside=dict(
        measured=dict(all=measured(inkling, gemma, rows.dead, gone, same, loose, np.ones(len(ids), bool)), quarter_that_words_doubts_most=measured(inkling, gemma, rows.dead, gone, same, loose, quarter),
                      that_quarter_without_inklings_failed_queries=measured(inkling, gemma, rows.dead, gone, same, loose, live)),
        free=free(q, records, receipt, quarter),
        lead_without_the_rival_that_leaves_out_inkling=min(v for k, v in told['leads'].items() if k != sides.OUTSIDE),
        lead_at_the_plans_price_for_gemma=sides.verdict(q, databases)['lead'],
        with_a_stronger_decider=sides.verdict(q, databases, decides=STRONGER, gemma=paid),
        finding_inklings_wrong_queries=dict(lead=one['twice'] - one[rival], rival_is=rival, one_list={names.get(k, k): v for k, v in one.items()}, a_quarter_of_each_database={names.get(k, k): v for k, v in by.items()}),
        gemma_doubts_itself=dict(wrong=int((~gemma).sum()), found_in_a_quarter=int((sides.top(q['own'], round(sides.SHARE*len(ids))) & ~gemma).sum())),
        may_ask=sides.sizes(len(ids), databases, paid)), cost=dict(tokens=round(paid[0]), seconds=round(paid[1])) | {k: receipt[k] for k in ('seconds_a_question', 'written', 'read', 'cached', 'context', 'digest', 'ollama', 'scores', 'least_memory_gb')})


if __name__ == '__main__':
    print(json.dumps(read(*map(Path, sys.argv[1:3]), json.loads(Path(sys.argv[3]).read_text())), indent=1))
