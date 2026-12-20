"""What changed between two arms on the short ledgers, question by question and twin pair by twin pair.

usage: pairs.py KEY.json BASE=ANSWERS.jsonl NEW=ANSWERS.jsonl. Rows whose id ends in -long are left out.
Diagnostic only: the rule in PLAN.md still decides. Twins differ in one fact, so a pair with both letters right
is the evidence that decisions follow the facts. A missing or unreadable ANSWER line can turn into a pair gain by format
alone, so `readable` counts only pairs where both arms gave a letter A to D on both twins. The named counts overlap.
"""
import json
from pathlib import Path
import sys

from grade import letter, parse, trim

STATES = ('right', 'letter only', 'wrong letter', 'abstained', 'malformed')


def state(case, reply):
    """right: letter and records as keyed. letter only: right letter, other records. abstained: U where an answer exists."""
    read = parse(trim(reply))
    if read is None:
        return 'malformed'
    if read == (case['answer'], case['evidence']):
        return 'right'
    if read[0] == 'U':
        return 'abstained'
    return 'letter only' if read[0] == case['answer'] else 'wrong letter'


def compare(key, base, new):
    pairs = {}
    for i, k in key.items():
        if k['pair']:
            pairs.setdefault(k['pair'], []).append(i)
    pairs = {p: ids for p, ids in pairs.items() if len(ids) == 2}

    def both(said, test):
        return {p for p, ids in pairs.items() if all(test(key[i], said[i]) for i in ids)}

    letters = lambda case, reply: letter(reply) == case['answer']  # noqa: E731
    whole = lambda case, reply: state(case, reply) == 'right'  # noqa: E731
    moves = {}
    for i, k in key.items():
        move = (state(k, base[i]), state(k, new[i]))
        if move[0] != move[1]:
            group = 'answerable' if k['answerable'] else 'unanswerable'
            moves.setdefault(group, {}).setdefault(' to '.join(move), []).append(i)
    answerable = {i for i, k in key.items() if k['answerable']}
    was, now = ({i: state(key[i], s[i]) for i in key} for s in (base, new))
    out = dict(pairs=len(pairs))
    for name, test in (('both letters', letters), ('both whole', whole)):
        a, b = both(base, test), both(new, test)
        out[name] = dict(base=len(a), new=len(b), gained=len(b - a), lost=len(a - b))
    chose = lambda case, reply: letter(reply) in tuple('ABCD')  # noqa: E731
    readable = both(base, chose) & both(new, chose)
    a, b = both(base, letters) & readable, both(new, letters) & readable
    out['readable'] = dict(pairs=len(readable), base=len(a), new=len(b), gained=len(b - a), lost=len(a - b),
                           left_out=len(pairs) - len(readable))
    out['named'] = dict(
        corrected_decision=sum(letter(base[i]) != key[i]['answer'] and letter(new[i]) == key[i]['answer'] for i in answerable),
        broken_decision=sum(letter(base[i]) == key[i]['answer'] and letter(new[i]) != key[i]['answer'] for i in answerable),
        repaired_citation=sum(was[i] == 'letter only' and now[i] == 'right' for i in answerable),
        broken_citation=sum(was[i] == 'right' and now[i] == 'letter only' for i in answerable),
        format_repaired=sum(was[i] == 'malformed' and now[i] != 'malformed' for i in key),
        format_broken=sum(was[i] != 'malformed' and now[i] == 'malformed' for i in key),
        abstention_gained=sum(not key[i]['answerable'] and was[i] != 'right' and now[i] == 'right' for i in key),
        abstention_lost=sum(not key[i]['answerable'] and was[i] == 'right' and now[i] != 'right' for i in key),
        abstained_wrongly=dict(base=sum(was[i] == 'abstained' for i in answerable), new=sum(now[i] == 'abstained' for i in answerable)))
    out['moves'] = {g: {m: len(ids) for m, ids in sorted(v.items())} for g, v in sorted(moves.items())}
    return out


def answers(path):
    return {r['id']: r['answer'] for r in map(json.loads, Path(path).read_text().splitlines()) if not r['id'].endswith('-long')}


if __name__ == '__main__':
    key = json.loads(Path(sys.argv[1]).read_text())
    (_, a), (_, b) = (x.split('=', 1) for x in sys.argv[2:4])
    print(json.dumps(compare(key, answers(a), answers(b)), indent=1))
