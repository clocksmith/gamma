"""Grade string answers. usage: grade.py KEY.json ARM=ANSWERS.jsonl ..."""
import json
from pathlib import Path
import sys


def right(reply, want):
    """The JSON string asked for. `strict` is false if the content is right but not written that way."""
    body = reply.strip('\n')
    if body.startswith('```') and body.endswith('```') and '\n' in body:
        body = body.split('\n', 1)[1].rsplit('```', 1)[0].strip('\n')
    try:
        got = json.loads(body)
    except ValueError:
        return body == want, False
    if isinstance(got, str):
        return got == want, got == want and body == reply.strip('\n')
    return body.strip() == want, False


def grade(key, answers):
    if [a['id'] for a in answers] != list(dict.fromkeys(a['id'] for a in answers)) or {a['id'] for a in answers} != set(key):
        raise ValueError('questions differ')
    marks = {a['id']: right(a['answer'], key[a['id']]['answer']) for a in answers}
    good = {i for i, m in marks.items() if m[0]}

    def by(part):
        out = {}
        for i in key:
            name = i.split('-')[part]
            hit, of = out.get(name, (0, 0))
            out[name] = hit + (i in good), of + 1
        return {k: f'{a} of {b}' for k, (a, b) in out.items()}

    return good, dict(right=len(good), strict=sum(m[1] for m in marks.values()), familiar=sum(not key[i]['new'] for i in good),
                      new=sum(key[i]['new'] for i in good), operation=by(0), length=by(1), kind=by(2), steps=sum(a['steps'] for a in answers),
                      thought_tokens=sum(a['think']['tokens'] for a in answers),
                      cut=sum(not a['ended'] or a['think']['started'] and not a['think']['closed'] for a in answers),
                      seconds=round(sum(a['wall_ns'] for a in answers) / 1e9, 1))


if __name__ == '__main__':
    key = json.loads(Path(sys.argv[1]).read_text())
    runs = dict(x.split('=', 1) for x in sys.argv[2:])
    done = {arm: grade(key, [json.loads(x) for x in Path(p).read_text().splitlines()]) for arm, p in runs.items()}
    print(json.dumps({arm: t for arm, (_, t) in done.items()}, indent=1))
