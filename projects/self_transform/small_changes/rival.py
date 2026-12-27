"""RIVAL.md's cheaper way: one more sentence at once, a program that takes the function out, and a second ask if it came back unchanged.

usage: rival.py ask ITEMS.jsonl QUESTIONS.jsonl [--again]
       rival.py take REPOSITORY COMMIT FILE REPLY.txt TAKEN.txt
       rival.py again ITEMS.jsonl ANSWERS.jsonl TAKES.json QUESTIONS.jsonl
       rival.py rule MARKS.json READING.json --first QUESTIONS ANSWERS TAKES MINUTES [--second QUESTIONS ANSWERS TAKES MINUTES]
       rival.py chance

`ask` writes the ten first requests for change.py's arm `once`. With --again it writes the second form of all ten, only to count their tokens.
`take` looks for the one function in a reply, whatever stands around it. It prints `said`: old, changed or none, and `other`: did other code stand there?
Unless it says none, TAKEN gets the function alone in a code block, for `marker.py mark`. It runs no test and prints no code. An old function is one
that marker.py calls unchanged: the same but for spaces, comments and kinds of quotes.
`again` writes the second requests, only for whole replies that are still the old function. TAKES holds for each id what `take` printed.
`rule` prints counts only. MARKS and READING are as in rule.py, for each request's last reply. MINUTES is a run's whole time, with loading and checks.
"""
import argparse
from collections import Counter
import json
from math import comb
from pathlib import Path
import re
import sys
import traceback

import marker
import rule
import template

COUNT, LEAD, SILENT = 10, 2, 2  # the frozen requests, the net lead that a thought needs, and the silent misses that a larger test needs
THOUGHT = dict(right=4, unknown=4, minutes=104)  # as published in RESULT.md
MUST = ' The function `{name}` has to change, and your reply is checked against the old version.'
AGAIN = ' You were asked this before, and `{name}` came back unchanged.'
WORDS = dict(
    lead='the thought leads: a larger test asks with a thought, and the rival is its comparison on the same fresh requests',
    level='the rival keeps up for less: a larger test asks in the rival\'s way, and buys no thought',
    few='the rival keeps up for less, but leaves too few silent misses: no larger test in this form',
    open='undecided: no larger test. At most a fresh screen of both ways, once the count shows enough supply, and no signals are planned before that')


def words(item, again=False):
    return template.ask(item) + (MUST + AGAIN*again).format(name=item['name'])


def write(items, out, again=False):
    Path(out).write_text(''.join(json.dumps(dict(id=r['id'], spec=words(r, again), code='', shown=[{}]*3)) + '\n' for r in items))
    print(len(items), 'requests')


def frozen(path):
    items = rule.lines(path)
    why = next(filter(None, map(template.refused, items.values())), None)
    if why or len(items) != COUNT:
        raise SystemExit(why or f'it takes the {COUNT} frozen items')
    return items


def find(reply, unit, script):
    """Every version of the function in the reply's code blocks, and whether other code stands there too. The search is the one in marker.written."""
    if script:
        ways = dict(statement=[('', '')], method=[('class X extends Y {\n', '\n}'), ('', '')], property=[('({\n', '\n})'), ('', '')])[unit['kind']]
    else:
        ways = [('', ''), ('if 1:\n', '')]
    found, other, parts = [], False, marker.blocks(reply)
    for block in parts:
        for head, tail in ways:
            text = (head + block + tail).encode()
            same = [u for u in marker.units(text, script) or [] if (u['name'], u['kind']) == (unit['name'], unit['kind'])]
            same = [u for u in same if not any(v is not u and v['start'] <= u['start'] and u['end'] <= v['end'] for v in same)]
            if same:
                around = text[len(head.encode()):same[0]['start']], text[same[0]['end']:len(text) - len(tail.encode())]
                other = other or not marker.alone(*(x.decode() for x in around), script)
                found += [text[u['start']:u['end']].decode() for u in same]
                break
    return found, other or len(parts) > 1


def take(repository, commit, file, reply, taken):
    old, new, _, unit = marker.one_function(repository, commit, file)
    script = Path(file).suffix in marker.SCRIPT
    found, other = find(reply.read_text(errors='replace'), unit, script)
    if len(found) != 1:
        return dict(said='none', other=other)
    fence = '`'*max(3, 1 + max(map(len, re.findall('`+', found[0])), default=0))
    alone = f'{fence}\n{found[0]}\n{fence}\n'
    # from here on it is what marker.py makes of TAKEN
    try:
        text = new[:unit['start']] + marker.written(alone, unit, script, re.match(rb'[ \t]*', new[unit['start']:])[0]) + new[unit['end']:]
    except marker.Stop:
        return dict(said='none', other=other)
    same = marker.units(text, script) is not None and marker.shape(text, script) == marker.shape(old, script)
    taken.write_text(alone)
    return dict(said='old' if same else 'changed', other=other)


def whole(answer):
    if answer['think']['started']:
        raise SystemExit('the rival has no thought')
    return answer['ended']


def load(questions, answers, takes):
    """A run's answers and takes by id. Both have to cover its questions."""
    asked, rows, took = rule.lines(questions), rule.lines(answers), rule.parse(Path(takes).read_text())
    if not set(asked) == set(rows) == set(took):
        raise SystemExit('the ids differ from the questions')
    if any(set(x) != {'said', 'other'} or x['said'] not in ('old', 'changed', 'none') for x in took.values()):
        raise SystemExit('a take that rival.py does not print')
    return rows, took


def still_old(rows, took):
    return [k for k in rows if whole(rows[k]) and took[k]['said'] == 'old']


def again(items, answers, takes, out):
    items = frozen(items)
    rows, took = load(answers, answers, takes)
    if set(rows) != set(items):
        raise SystemExit('the ids differ from the items')
    left = set(still_old(rows, took))
    if not left:
        return print('0 requests')
    write([r for k, r in items.items() if k in left], out, again=True)


def verdict(right, silent, unknown, minutes):
    """Every way to settle the unknown replies on both sides has to agree on who leads."""
    leads = {THOUGHT['right'] + a - right - b >= LEAD for a in range(THOUGHT['unknown'] + 1) for b in range(unknown + 1)}
    if leads == {True}:
        return 'lead'
    if leads == {False} and minutes < THOUGHT['minutes']:
        return 'level' if silent >= SILENT else 'few' if silent + unknown < SILENT else 'open'
    return 'open'


def judge(marks, reading, first, second=None):
    rows, took = load(*first[:3])
    if len(rows) != COUNT:
        raise SystemExit(f'it takes the {COUNT} frozen questions')
    left, minutes = still_old(rows, took), float(first[3])
    if bool(left) != bool(second):
        raise SystemExit('a second run belongs to replies that are still the old function, and only to them')
    if second:
        rows2, took2 = load(*second[:3])
        if set(rows2) != set(left):
            raise SystemExit('the second run did not ask exactly the replies that are still the old function')
        rows, took, minutes = rows | rows2, took | took2, minutes + float(second[3])
    marks, seen = rule.parse(Path(marks).read_text()), rule.parse(Path(reading).read_text())
    if set(seen) != set(rows) or not set(marks) <= set(rows) or any(x not in ('right', 'silent', 'open', 'unknown') for x in seen.values()):
        raise SystemExit('marks or reading do not fit the questions')
    n = Counter()
    for k, r in rows.items():
        found = 'open' if took[k]['said'] != 'changed' else rule.kind(marks[k]) if k in marks else 'unknown'
        n[found if whole(r) and found == seen[k] else 'unknown'] += 1
        n['differ'] += whole(r) and found != seen[k]
        n['cut'] += not whole(r)
        n['still_old'] += whole(r) and took[k]['said'] == 'old'
        n['other_code'] += took[k]['other']
    out = {k: n[k] for k in ('right', 'silent', 'open', 'unknown', 'differ', 'cut', 'still_old', 'other_code')}
    out |= dict(asked_again=len(left), minutes=minutes, questions=[rule.sha256(Path(x[0]).read_bytes()).hexdigest() for x in (first, second) if x])
    out['said'] = WORDS[verdict(n['right'], n['silent'], n['unknown'], minutes)]
    print(json.dumps(out, indent=1))
    return out


def rates(p, unknown=0.):
    """Ten independent replies, each unknown with chance `unknown` and otherwise right with chance p. The price and the silent misses are left out."""
    out = dict(lead=0., level=0., open=0.)
    for u in range(COUNT + 1):
        for r in range(COUNT - u + 1):
            chance = comb(COUNT, u)*unknown**u*(1 - unknown)**(COUNT - u)*comb(COUNT - u, r)*p**r*(1 - p)**(COUNT - u - r)
            out[verdict(r, SILENT, u, 0)] += chance
    return out


def chance():
    print('chance that a reply of the rival is right, if it is not unknown | that it is unknown | the thought leads | the rival keeps up | undecided')
    for u in (0, .1):
        for p in (0, .1, .2, .3, .4, .5, .6, .7, .8, .9):
            print(f'{p:.0%} | {u:.0%} |', ' | '.join(f'{x:.1%}' for x in rates(p, u).values()))


def command(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    does = p.add_subparsers(dest='use', required=True)
    q = does.add_parser('ask')
    q.add_argument('items')
    q.add_argument('out')
    q.add_argument('--again', action='store_true')
    q = does.add_parser('take')
    q.add_argument('repository', type=Path)
    q.add_argument('commit')
    q.add_argument('file')
    q.add_argument('reply', type=Path)
    q.add_argument('taken', type=Path)
    q = does.add_parser('again')
    for x in ('items', 'answers', 'takes', 'out'):
        q.add_argument(x)
    q = does.add_parser('rule')
    q.add_argument('marks')
    q.add_argument('reading')
    for x in ('--first', '--second'):
        q.add_argument(x, nargs=4, metavar=('QUESTIONS', 'ANSWERS', 'TAKES', 'MINUTES'), required=x == '--first')
    does.add_parser('chance')
    a = p.parse_args(argv)
    if a.use == 'ask':
        write(list(frozen(a.items).values()), a.out, a.again)
    elif a.use == 'take':
        try:
            print(json.dumps(take(a.repository, a.commit, a.file, a.reply, a.taken)))
        except marker.Stop as why:
            raise SystemExit(marker.REASONS[str(why)]) from None
        except Exception as e:  # its words could quote a reply
            lines = [x.lineno for x in traceback.extract_tb(e.__traceback__) if x.filename == __file__]
            raise SystemExit(f'stopped by an unexpected error, {type(e).__name__} at lines {lines}') from None
    elif a.use == 'again':
        again(a.items, a.answers, a.takes, a.out)
    elif a.use == 'rule':
        judge(a.marks, a.reading, a.first, a.second)
    else:
        chance()


if __name__ == '__main__':
    command(sys.argv[1:])
