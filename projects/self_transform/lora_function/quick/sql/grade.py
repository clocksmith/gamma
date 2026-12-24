"""Mark SQL replies by running them. Written by 1B from the author's description, then compared with the author's own code in test_grade.py.

usage: grade.py KEY.jsonl DATABASES MARKS.json ARM=ANSWERS.jsonl...
MARKS.json is what quick_read.py wants: for each arm, true or false for every question. The report beside it adds two marks that decide nothing.
`author` is the author's own rule, which reads from the first "select" or "with" even inside a sentence, so "you can do this with SELECT ..." is
wrong there. Ours goes on to the next one when the text is not SQL. `loose` is right apart from the order of columns, extra columns, repeated
rows and the order of rows. Both show how much of a gain is form.
"""
from collections import Counter
from hashlib import sha256
import json, re, sqlite3, sys, time
from pathlib import Path

SECONDS, ROWS = 30, 1_000_000
FENCE = re.compile(r'```[a-zA-Z]*\s*\n?(.*?)```', re.S)
START = re.compile(r'\b(?:select|with)\b', re.I)
ORDER = re.compile(r'\border\s+by\b', re.I)
INSIDE = re.compile(r'(?:[()]|\b(?:union|all|except|intersect|as))\s*$', re.I)  # a SELECT after one of these belongs to the query before it
NOT_SQL = re.compile('syntax error|unrecognized token|incomplete input')


def queries(reply):
    """What may be the query, in order. The first is the author's: the first fenced block if there is one, from its first SELECT or WITH to the first semicolon."""
    block = FENCE.search(reply)
    text = block.group(1) if block else reply
    for n, start in enumerate(START.finditer(text)):
        before = text[:start.start()]
        if n and (';' in before or INSIDE.search(before)): continue
        whole = text[start.start():].split(';')[0].strip()
        yield whole
        if (short := re.split(r'\n\s*\n', whole)[0].strip()) != whole: yield short  # words after the query


def rows(file, sql):
    end = time.monotonic() + SECONDS
    con = sqlite3.connect(f'file:{file}?mode=ro', uri=True)
    try:
        con.text_factory = lambda b: b.decode('utf-8', 'replace')
        con.set_progress_handler(lambda: time.monotonic() > end, 10_000)
        got = con.execute(sql).fetchmany(ROWS + 1)
    finally:
        con.close()
    if len(got) > ROWS: raise ValueError('too many rows')
    return got


def loose(gold, got):
    """Do some of the reply's columns, in some order, hold the key's rows, repeats aside?"""
    if not gold or not got: return not gold and not got
    want, have = len(gold[0]), len(got[0])
    cols = [{r[j] for r in got} for j in range(have)]
    fits = [[j for j in range(have) if cols[j] == {r[i] for r in gold}] for i in range(want)]
    target, budget = set(gold), [5000]
    def go(picked):
        if len(picked) == want:
            budget[0] -= 1
            return {tuple(r[j] for j in picked) for r in got} == target
        return budget[0] > 0 and any(go(picked + [j]) for j in fits[len(picked)] if j not in picked)
    return go([])


def mark(file, gold_sql, reply):
    gold = rows(file, gold_sql)  # a key that fails to run stops the grading
    first = None
    for n, sql in enumerate(queries(reply)):
        try: got = rows(file, sql)
        except (sqlite3.Error, ValueError, OverflowError) as e:
            first = first or dict(right=False, author=False, loose=False, why=str(e)[:200], sql=sql)
            if NOT_SQL.search(str(e)): continue  # only text that is not SQL is passed over, never a query that names a wrong column
            return first if n == 0 else dict(first, why=str(e)[:200], sql=sql)
        right = gold == got if ORDER.search(gold_sql) else Counter(gold) == Counter(got)
        return dict(right=right, author=right and n == 0, loose=right or loose(gold, got), why=None if right else 'other rows', sql=sql)
    return first or dict(right=False, author=False, loose=False, why='no query', sql='')


def lines(p): return [json.loads(x) for x in Path(p).read_text().splitlines()]


def pinned(folder, names, pins=Path(__file__).with_name('DATABASES.sha256')):
    want = {b: a for a, b in (x.split('  ') for x in pins.read_text().splitlines())}
    for n in sorted(names):
        if sha256((folder/n/f'{n}.sqlite').read_bytes()).hexdigest() != want[f'{n}/{n}.sqlite']: raise ValueError('database ' + n)


if __name__ == '__main__':
    key, folder, out = {r['id']: r for r in lines(sys.argv[1])}, Path(sys.argv[2]), Path(sys.argv[3])
    names = {r['db_id'] for r in key.values()}
    pinned(folder, names)
    report = {}
    for arm, file in (x.split('=', 1) for x in sys.argv[4:]):
        said = lines(file)
        if len(said) != len(key) or {r['id'] for r in said} != set(key): raise ValueError('answers and key differ: ' + arm)
        report[arm] = {r['id']: mark(folder/key[r['id']]['db_id']/f"{key[r['id']]['db_id']}.sqlite", key[r['id']]['gold'], r['answer']) for r in said}
    pinned(folder, names)
    out.write_text(json.dumps({a: {i: m['right'] for i, m in r.items()} for a, r in report.items()}, indent=1, sort_keys=True) + '\n')
    out.with_suffix('.report.json').write_text(json.dumps(dict(sqlite=sqlite3.sqlite_version, arms=report), indent=1, sort_keys=True) + '\n')
    for a, r in report.items(): print(a, 'right', sum(m['right'] for m in r.values()), 'author', sum(m['author'] for m in r.values()), 'loose', sum(m['loose'] for m in r.values()), 'not SQL', sum(m['why'] == 'no query' or bool(NOT_SQL.search(m['why'] or '')) for m in r.values()), 'of', len(r))
