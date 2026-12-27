"""The program before and behind Inkling in SCREEN.md. It loads no model and sees no key.

usage: behind.py practice PROMPT.txt OUT                       four messages in wording A from a public seed: OUT/questions.jsonl and OUT/catalog.json
       behind.py ask PROMPT.txt REQUESTS.jsonl QUESTIONS.jsonl  puts each request into the prompt, for kit_read.py
       behind.py find CATALOG.json QUESTIONS.jsonl RUN OUT.json  the kit for each of Inkling's answers in RUN/once

`find` prints how many answers could be used and why the others couldn't. An answer that can't be used gets the kit "", which is always wrong.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import catalog as drawn
import lookup
import words

MARK, PUBLIC = '{message}', 'screen-practice'
SETTINGS = dict(arm='once', level='0.2', shown=False, opened=True, thought_cap=0, window=2048, answer_cap=100, lanes=12)


def lines(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def need(true, why):
    if not true:
        raise SystemExit(why)


def ask(prompt, rows, out):
    text = Path(prompt).read_text().strip()
    need(text.count(MARK) == 1, f'the prompt needs {MARK} once')
    need(rows and len({r['id'] for r in rows}) == len(rows) and all(set(r) == {'id', 'message'} for r in rows), 'requests hold an id and a message')
    with Path(out).open('x') as file:  # the worker expects a code field and three solved tasks, and this arm uses neither
        file.writelines(json.dumps(dict(id=r['id'], spec=text.replace(MARK, r['message']), code='', shown=[{}]*3)) + '\n' for r in rows)
    print(len(rows), 'questions', sha256(Path(out).read_bytes()).hexdigest())


def practice(prompt, out):
    shop, _, solved = drawn.make(PUBLIC)
    out = Path(out)
    out.mkdir()
    (out/'catalog.json').write_text(json.dumps(shop, indent=1) + '\n')
    ask(prompt, [dict(id=f'practice-{n}', message=c['message']) for n, c in enumerate(solved[:4])], out/'questions.jsonl')


def facts(answer):
    """The four facts of an answer, or in words why it can't be used. One JSON object, bare or in one code fence, and nothing beside it."""
    fenced = re.fullmatch(r'```(?:json)?\n(.*)\n```', answer.strip(), re.S)
    try:
        pairs = json.loads(fenced[1] if fenced else answer, object_pairs_hook=lambda x: ('object', x))
    except (ValueError, RecursionError):
        return 'no JSON'
    if not (isinstance(pairs, tuple) and sorted(k for k, _ in pairs[1]) == ['job', 'machine', 'options', 'serial']):
        return 'not the four keys'
    said = dict(pairs[1])
    if isinstance(said['serial'], str) and re.fullmatch(r'[0-9]{1,9}', said['serial']):
        said['serial'] = int(said['serial'])
    if type(said['machine']) is not str or type(said['serial']) is not int or said['job'] not in words.JOBS:
        return 'a value that is no name, number or job'
    if type(said['options']) is not list or any(x not in words.OPTIONS for x in said['options']):
        return 'an option that the catalog lacks'
    return said


def kit(catalog, said):
    """The kit for four facts, or in words why there is none. The machine is the one whose name, older name or plate code `lookup` finds nearest."""
    near = lookup.find_mentions(catalog, said['machine'].lower())
    if not near:
        return None, 'a machine that the catalog lacks'
    machine = max(near, key=lambda m: m[2])[3]
    revisions = [r for r in machine['revisions'] if r['first_serial'] <= said['serial']]
    if not revisions:
        return None, 'a serial number below the first'
    found = revisions[-1]['kits'][said['job']]
    for e in machine['exceptions']:
        if e['job'] == said['job'] and e['option'] in said['options']:
            found = e['kit']
    return catalog['withdrawn'].get(found, found), 'used'


def find(shop, questions, run, out):
    run = Path(run)/'once'
    receipt, answers, asked = json.loads((run/'receipt.json').read_text()), lines(run/'answers.jsonl'), [q['id'] for q in lines(questions)]
    sha = lambda path: sha256(Path(path).read_bytes()).hexdigest()
    need(receipt['data'] == sha(questions) and receipt['answers'] == sha(run/'answers.jsonl'), 'the receipt names other questions or answers')
    need(all(receipt[k] == v for k, v in SETTINGS.items()), 'the run had other settings')
    need(sorted(a['id'] for a in answers) == sorted(asked) and len(set(asked)) == len(asked), 'not one answer for each question')
    need(not any(a['think']['started'] for a in answers), 'an answer with a thought')
    shop, kits, why = json.loads(Path(shop).read_text()), {}, Counter()
    for a in answers:
        said = facts(a['answer']) if a['ended'] else 'unfinished'
        kits[a['id']], reason = (None, said) if isinstance(said, str) else kit(shop, said)
        why[reason] += 1
    with Path(out).open('x') as file:
        json.dump({i: k or '' for i, k in kits.items()}, file, indent=1)
    print(sha(out), Path(out).name)
    print(why.pop('used', 0), 'of', len(answers), 'answers could be used', dict(why) or '')


def main(what, *rest):
    if what == 'ask':
        ask(rest[0], lines(rest[1]), rest[2])
    else:
        dict(practice=practice, find=find)[what](*rest)


if __name__ == '__main__':
    if dict(practice=4, ask=5, find=6).get((sys.argv + [''])[1]) != len(sys.argv):
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
