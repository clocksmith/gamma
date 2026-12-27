"""THOUGHT-SCREEN.md's free step 0, on answers that exist: could even a perfect new score pass? Prints counts only, never an id, a name, a query or a thought. It runs no model.
usage: thought_count.py BOTH FAST KEY.jsonl DATABASES REQUESTS.jsonl TOKENIZER.json

The first four are ground_count.py's, which runs first and has to say "ground" again. REQUESTS is both.jsonl, what `both` was asked. TOKENIZER is Inkling's.
The rivals here need no model. They were fixed before anyone counted them, each with its direction: higher means more doubtful.
"""
from collections import Counter
from contextlib import redirect_stdout
from fractions import Fraction
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import sys

import ground_count as g

LEAD, MOST, EXTENT = 2, 7, 1024  # the lead asked for, the most that a rival may catch so that this lead is possible, and the tokens that 20 of the 24 blocks see
SHAPE = (r'\bjoin\b', r'\bselect\b', r'\bgroup by\b', r'\border by\b', r'\bwhere\b', r'\bdistinct\b', r'\b(?:union|intersect|except)\b', r'\bin\s*\(', r'\blike\b', r'[<>=]')  # signals.py's
RULES = '\n\nThe result must have this form:'  # build2.py puts this after the tables


def weights(score, reviews):
    """How much of each answer is reviewed: 1 above the cut, 0 below it, and for a tie at the cut the places left over the size of the tie."""
    cut = sorted(score, reverse=True)[reviews - 1]
    above, tied = sum(s > cut for s in score), score.count(cut)
    return [Fraction(s > cut) if s != cut else Fraction(reviews - above, tied) for s in score]


def leads(new, rival, wrong, base):
    """How many more wrong answers the list `new` holds than `rival`, and the least that is left of it when one database's share is taken out of both lists."""
    gain = Counter()
    for a, b, w, d in zip(new, rival, wrong, base):
        gain[d] += (a - b)*w
    lead = sum(gain.values())
    return lead, min(lead - x for x in gain.values())


def outside(row, said, tok):
    """The share of the tables' tokens that 20 of the 24 blocks can't see when the first token of the answer is chosen. The prompt has to be the one that was answered."""
    system, user = row['messages']
    turn = lambda who, words: who + '<|content_text|>' + words + '<|end_message|>'
    head = turn('<|message_system|>', system['content']) + turn('<|message_system|>', 'Thinking effort level: 0') + '<|message_user|><|content_text|>'
    code = tok.encode(head + user['content'] + '<|end_message|><|message_model|>', add_special_tokens=False)
    g.need(sha256(str(code.ids).encode()).hexdigest() == said['prompt_sha'] and user['content'].count(RULES) == 1, 'another prompt than the one that was answered')
    stop = len(head) + user['content'].index(RULES)
    tables = [n for n, (a, b) in enumerate(code.offsets) if b > len(head) and a < stop]
    answer = len(code.ids) + said['think']['tokens'] + 4  # the thought's opener, its end, and two tokens that open the answer
    return Fraction(sum(n < answer - EXTENT for n in tables), len(tables))


def rivals(rows, both, fast, asked, tok):
    length = [r['think']['tokens'] for r in rows]
    differ = [not g.same(both[r['id']], fast[r['id']]) for r in rows]
    got = [both[r['id']]['rows'] for r in rows]
    return {'longer thought': length, "rows differ from fast's": differ, 'rows differ, then longer thought': list(zip(differ, length)),
            'longer answer': [r['answer_tokens'] for r in rows], 'more parts in the query': [sum(len(re.findall(p, both[r['id']]['sql'].lower())) for p in SHAPE) for r in rows],
            'more columns returned': [len(x[0]) for x in got], 'repeated rows or an empty value': [len(set(x)) < len(x) or any(v is None for y in x for v in y) for x in got],
            'more of the tables out of view': [outside(asked[r['id']], r, tok) for r in rows]}


def judge(scores, wrong, base):
    """Rule e: no cheap rival may catch more than MOST. Rule i: a list with every wrong answer has to lead each of them by LEAD, and to lead still without any one database."""
    reviews = len(wrong)//4
    g.need(sum(wrong) <= reviews, 'more wrong answers than reviews')
    out = {}
    for k, v in scores.items():
        list_ = weights(v, reviews)
        lead, left = leads([Fraction(w) for w in wrong], list_, wrong, base)
        out[k] = dict(caught=sum(a for a, w in zip(list_, wrong) if w), lead=lead, left=left)
    if max(x['caught'] for x in out.values()) > MOST:
        said = 'closed: a cheap rival leaves too little'
    elif min(x['lead'] for x in out.values()) < LEAD:
        said = 'closed: even a perfect list has no lead of 2'
    elif min(x['left'] for x in out.values()) <= 0:
        said = 'closed: even a perfect list leads in one database only'
    else:
        said = 'open: a perfect list could pass'
    return dict(eligible=len(wrong), wrong=sum(wrong), reviews=reviews, said=said,
                rivals={k: dict(caught=round(float(x['caught']), 2), a_perfect_list_leads_by=round(float(x['lead']), 2), and_without_one_database_by_at_least=round(float(x['left']), 2)) for k, x in out.items()})


def main(both, fast, key, folder, requests, tokenizer):
    from tokenizers import Tokenizer
    with redirect_stdout(StringIO()):
        before = g.main(both, fast, key, folder)
    g.need(before['said'].startswith('ground'), 'ground_count.py does not say ground')
    g.need(g.sha(requests) == g.pins('PINS2.sha256')['both.jsonl'], 'other requests')
    said = {a: g.grade.lines(run/'answers.jsonl')[:g.FIRST] for a, run in dict(both=both, fast=fast).items()}
    key, asked = {r['id']: r for r in g.grade.lines(key)}, {r['id']: r for r in g.grade.lines(requests)}
    marks = {a: g.marked(rows, key, folder) for a, rows in said.items()}
    rows = [r for r in said['both'] if r['think']['closed'] and r['ended'] and marks['both'][r['id']]['rows']]
    wrong = [not marks['both'][r['id']]['right'] for r in rows]
    first = before[f'first_{g.FIRST}']
    g.need((sum(wrong), len(wrong) - sum(wrong)) == (first['wrong']['eligible'], first['right']['eligible']), 'other answers than in the first count')
    out = judge(rivals(rows, **marks, asked=asked, tok=Tokenizer.from_file(str(tokenizer))), wrong, [key[r['id']]['db_id'] for r in rows])
    print(json.dumps(out, indent=1))
    return out


def command(words):
    try:
        main(*(Path(x).resolve() for x in words))
    except Exception:
        raise SystemExit('stopped by an unexpected error, which is not shown because it could name a file or quote an answer') from None


if __name__ == '__main__':
    command(sys.argv[1:])
