"""Second score: the characters an answer gives, whatever object it is wrapped in. usage: content.py KEY.json ARM=ANSWERS.jsonl ...

The frozen score in grade.py decides whether an adapter qualifies. This one says how much of a gain is format.
Every reply has one reading, fixed without looking at the key.
"""
import json
from pathlib import Path
import sys

from grade import right

NUMBERS = {'count', 'find', 'distinct'}


def single(fields):
    if len(fields) != 1:  # several fields, or one field written twice
        raise ValueError('not one field')
    return dict(fields)


def opened(reply, op):
    """The value of a one-field object, or None if the reply is anything else."""
    body = reply.strip()
    if body.startswith('```') and body.endswith('```') and '\n' in body:
        body = body.split('\n', 1)[1].rsplit('```', 1)[0].strip()
    try:
        value = json.loads(body, object_pairs_hook=single)
    except ValueError:
        return None
    if not isinstance(value, dict):
        return None
    value, = value.values()
    if type(value) is int and op in NUMBERS:
        return str(value)
    if not isinstance(value, str):
        return None
    # No question contains a quote mark, so a value that is itself a JSON string can only be a string written twice over.
    try:
        inner = json.loads(value) if value.startswith('"') else value
    except ValueError:
        return value
    return inner if isinstance(inner, str) else value


def joined(reply, op):
    """A bare list of single characters as one string, on questions whose answer is text."""
    if op in NUMBERS:
        return None
    try:
        value = json.loads(reply.strip())
    except ValueError:
        return None
    if isinstance(value, list) and value and all(isinstance(x, str) and len(x) == 1 for x in value):
        return ''.join(value)
    return None


def score(key, answers):
    if len(answers) != len(key) or {a['id'] for a in answers} != set(key):
        raise ValueError('questions differ')
    frozen, content, lists = set(), set(), set()
    for a in answers:
        i, want = a['id'], key[a['id']]['answer']
        op = i.split('-')[0]
        if right(a['answer'], want)[0]:
            frozen.add(i)
        value = opened(a['answer'], op)
        if (i in frozen) if value is None else (value == want):
            content.add(i)
        if i in content or joined(a['answer'], op) == want:
            lists.add(i)
    return dict(frozen=frozen, content=content, lists=lists)


def compare(a, b, ids):
    """Arm a against arm b on some questions."""
    pair = {name: dict(gained=len((a[name] - b[name]) & ids), lost=len((b[name] - a[name]) & ids)) for name in a}
    # Wins under the frozen score where b already had the characters right.
    pair['format_only'] = len((a['frozen'] - b['frozen']) & b['content'] & ids)
    return pair


if __name__ == '__main__':
    key = json.loads(Path(sys.argv[1]).read_text())
    runs = dict(x.split('=', 1) for x in sys.argv[2:])
    done = {arm: score(key, [json.loads(x) for x in Path(p).read_text().splitlines()]) for arm, p in runs.items()}
    parts = dict(all=set(key), familiar={i for i in key if not key[i]['new']}, new={i for i in key if key[i]['new']})
    print(json.dumps({arm: {part: dict(right={name: len(s & ids) for name, s in sets.items()},
                                       against={other: compare(sets, base, ids) for other, base in done.items() if other != arm})
                            for part, ids in parts.items()} for arm, sets in done.items()}, indent=1))
