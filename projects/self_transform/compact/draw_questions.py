"""Draw the trial's 128 questions on Suby. usage: draw_questions.py G1_GROUPS.json... OUT   It prints counts and hashes, never a question or a query.

It sits beside goal 1's draw.py, goal 2's draw_g2.py and what those need. Everything comes from Spider's training part, from databases that goal 1
does not use. The development part stays closed: goal 4's blind test may need it. The 32 databases with the fewest key queries, but at least four,
give four questions each. That leaves the large ones for goal 2. No two questions of a database have the same rows as their answer. The file's
order is random, so its first 32 and 64 questions are fair samples too.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import build
import build2
import draw
import draw_g2
import grade

SALT, DATABASES, EACH = 'compact 1', 32, 4


def main():
    *used, out = sys.argv[1:]
    place = lambda i: sha256(f'{SALT}|{i}'.encode()).hexdigest()
    draw_g2.place = place  # goal 2's rule with our own order
    closed = {d for f in used for d, _ in json.loads(Path(f).read_text()).values()}
    source = json.loads((build.RAW/'train_spider.json').read_text())
    tables = {d: build.user(d, '').split(build2.MARK)[0] for d in {r['db_id'] for r in source}}
    rows = [dict(id=f'spider-train-{n}', db_id=r['db_id'], tables=tables[r['db_id']], question=r['question'].strip(), query=build.flat(r['query'])) for n, r in enumerate(source)]
    asked = {x['question'].split(build2.MARK)[0] for x in build.lines(build.HERE/'examples.jsonl')}
    if len(closed) != draw.DATABASES or not closed <= set(tables):
        raise SystemExit("not goal 1's groups")
    taken = closed | {d for d, t in tables.items() if t in asked or len(t) > draw.LONGEST}
    picked, groups, held = draw_g2.pick(rows, taken, draw.looked_up(build, build2) | set(build.WRONG), lambda r: draw.outcome(build.db(r['db_id']), r['query'], grade.rows), len(tables), EACH)
    names = set(sorted({d for d, _ in groups.values()}, key=lambda d: (held[d], place(d)))[:DATABASES])
    picked = [r for r in picked if r['db_id'] in names]
    if len(picked) != DATABASES * EACH or len(names) != DATABASES or names & closed or len({r['id'] for r in picked}) != len(picked):
        raise SystemExit('the draw is not what the plan says')
    picked.sort(key=lambda r: place('order|' + r['id']))
    out = Path(out)
    out.mkdir(mode=0o700)
    text = lambda items: ''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in items)
    say = lambda r: r['tables'] + '\n\n' + build2.RULES + build2.MARK + r['question']
    (out/'requests.jsonl').write_text(text(dict(id=r['id'], messages=[dict(role='system', content=build.SYSTEM), dict(role='user', content=say(r))]) for r in picked))
    (out/'key.jsonl').write_text(text(dict(id=r['id'], db_id=r['db_id'], gold=r['query']) for r in picked))
    (out/'DATABASES.sha256').write_text(''.join(f'{sha256(build.db(d).read_bytes()).hexdigest()}  {d}/{d}.sqlite\n' for d in sorted(names)))
    (out/'DRAW.sha256').write_text(''.join(f'{sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(out.iterdir())))
    print(len(picked), 'questions on', len(names), 'of', len(held), 'open databases;', sum(n >= 13 for d, n in held.items() if d not in names), 'others still hold 13 key queries or more')
    print((out/'DRAW.sha256').read_text(), end='')


if __name__ == '__main__':
    main()
