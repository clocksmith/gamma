"""Draw G1's questions on Suby. usage: draw.py OUT, or draw.py --count. It prints counts and hashes, never a question or a query.

It sits beside build.py, build2.py, grade.py and round 1's requests.jsonl, examples.jsonl, hf/ and spider_raw/. Everything comes from Spider's
training part. Spider's development part is not touched, except that round 2's lookup reads round 1's questions, without their queries.

Queries on one database count as ONE key query if they read the same tables and return the same rows, whatever the order of rows and columns.
A key query is left out, with all its questions, if round 2 shows it as an example. The lookup is made again, and its hash has to be the
published one. So are queries that fail or return nothing here, the databases of the solved examples, and those with very long tables.
Then the databases with the most key queries are taken. Each gives half of them, at most MOST, to the development part and as many others to the
fresh part, with at most two questions of each. So the parts share every database and no key query.
"""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys

SALT, DATABASES, MOST, LEAST, LONGEST, WORDINGS, ENOUGH = 'g1 written 2', 36, 24, 10, 3000, 2, 1200
PICKS = '5be3d6d15073b8bd3270466ed35439e69c5587e21a2a721ebdd246af652f6bcd'  # picks.jsonl in quick/sql/made/MADE.sha256
place = lambda i: sha256(f'{SALT}|{i}'.encode()).hexdigest()
plain = lambda words: re.sub(r'\s+', '', words).lower().rstrip(';').replace('"', "'")


def split(rows, shown=(), gone=(), result=lambda r: plain(r['query'])):
    """`rows` hold id, db_id, tables, question and query. `shown` are databases to leave out and `gone` ids whose key queries go. `result` gives
    what makes two queries on one database the same key query, or None for a query that fails or returns nothing."""
    left, open_ = dict(databases=0, does_not_run=0, shown_in_round_2=0, same_words=0), []
    for r in sorted(rows, key=lambda r: place(r['id'])):
        if r['db_id'] in shown or len(r['tables']) > LONGEST:
            left['databases'] += 1
        elif (key := result(r)) is None:
            left['does_not_run'] += 1
        else:
            open_.append((r, (r['db_id'], key)))
    lost, by, said = {key for r, key in open_ if r['id'] in gone}, defaultdict(lambda: defaultdict(list)), {}
    for r, key in open_:
        words = r['db_id'], plain(r['question'])
        if key in lost or words in said:
            left['shown_in_round_2' if key in lost else 'same_words'] += 1
            continue
        said[words] = key
        by[r['db_id']][key[1]].append(r)
    names = sorted((d for d in by if len(by[d]) >= 2*LEAST), key=lambda d: (-len(by[d]), place(d)))[:DATABASES]
    out, groups = dict(development=[], fresh=[]), {}
    for d in names:
        keys = sorted(by[d], key=lambda k: place(d + '|' + k))
        each = min(MOST, len(keys)//2)
        for n, k in enumerate(keys[:2*each]):
            for r in by[d][k][:WORDINGS]:
                out['development' if n < each else 'fresh'].append(r)
                groups[r['id']] = [d, f'{d}|{n:02d}']
    return out, groups, left


def reads(file, sql):
    """The tables that SQLite reads for a query."""
    seen, con = set(), sqlite3.connect(f'file:{file}?mode=ro', uri=True)

    def note(action, table, *_):
        if action == sqlite3.SQLITE_READ:
            seen.add(table.lower())
        return sqlite3.SQLITE_OK
    try:
        con.set_authorizer(note)
        con.execute('EXPLAIN ' + sql).fetchall()
    finally:
        con.close()
    return seen


def outcome(file, sql, rows):
    """One name for the tables that a query reads and the rows it returns, in any order of rows and columns. None if it fails or returns nothing."""
    try:
        got = rows(file, sql)
        return sha256(repr((sorted(reads(file, sql)), sorted(sorted(map(repr, r)) for r in got))).encode()).hexdigest() if got else None
    except (sqlite3.Error, ValueError, OverflowError):
        return None


def looked_up(build, build2):
    """The training questions that round 2 shows as examples, made again as build2.build() makes them."""
    lookup, picks = build2.Lookup(build.lines(build.HF/'sft_effort_none.jsonl')), []
    for r in build.lines(build.HERE/'requests.jsonl'):
        picks.append(dict(id=r['id'], shown=[x['id'] for x in lookup.closest(*build2.split(r['messages'][1]['content']))]))
    if sha256(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in picks).encode()).hexdigest() != PICKS:
        raise ValueError("not round 2's examples")
    return {i for r in picks for i in r['shown']}


def main():
    import build
    import build2
    import grade
    source = json.loads((build.RAW/'train_spider.json').read_text())
    tables = {d: build.user(d, '').split(build2.MARK)[0] for d in {r['db_id'] for r in source}}
    rows = [dict(id=f'spider-train-{n}', db_id=r['db_id'], tables=tables[r['db_id']], question=r['question'].strip(), query=build.flat(r['query'])) for n, r in enumerate(source)]
    asked = {x['question'].split(build2.MARK)[0] for x in build.lines(build.HERE/'examples.jsonl')}
    done = {}

    def result(r):
        key = r['db_id'], plain(r['query'])
        if key not in done:
            done[key] = outcome(build.db(r['db_id']), r['query'], grade.rows)
        return done[key]
    parts, groups, left = split(rows, {d for d, t in tables.items() if t in asked}, looked_up(build, build2) | set(build.WRONG), result)
    print('questions left out:', left)
    for name, part in parts.items():
        print(name, len(part), 'questions,', len({groups[r['id']][1] for r in part}), 'key queries,', len({r['db_id'] for r in part}), 'databases')
    if min(map(len, parts.values())) < ENOUGH:
        raise ValueError(f'under {ENOUGH} questions in a part: the plan needs new numbers')
    if sys.argv[1] == '--count':
        return
    out = Path(sys.argv[1])
    out.mkdir(mode=0o700)
    text = lambda items: ''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in items)
    for name, part in parts.items():
        files = {'requests.jsonl': text(dict(id=r['id'], messages=[dict(role='system', content=build.SYSTEM), dict(role='user', content=r['tables'] + '\n\n' + build2.RULES + build2.MARK + r['question'])]) for r in part),
                 'key.jsonl': text(dict(id=r['id'], db_id=r['db_id'], gold=r['query']) for r in part), 'groups.json': json.dumps({r['id']: groups[r['id']] for r in part})}
        for kind, words in files.items():
            (out/f'{name}-{kind}').write_text(words)
    names = sorted({r['db_id'] for part in parts.values() for r in part})
    (out/'DATABASES.sha256').write_text(''.join(f'{sha256(build.db(d).read_bytes()).hexdigest()}  {d}/{d}.sqlite\n' for d in names))
    (out/'DRAW.sha256').write_text(''.join(f'{sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(out.iterdir()) if f.name != 'DRAW.sha256'))
    print((out/'DRAW.sha256').read_text(), end='')


if __name__ == '__main__':
    main()
