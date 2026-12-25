"""Do two answers to one question return the same rows? usage: pairs.py FIRST.jsonl SECOND.jsonl GROUPS.json DATABASES OUT.json

Anyone with the database can see this without the right answer. It needs G1's grade.py for how a query is read and run, and opens no key.
OUT holds for each id: the second query fails; it returns nothing; both return the same rows in the same order; the same rows in any order.
grade.py counts the order of rows only if the key sorts, and nobody but the grader sees the key. So only the third of these means the same mark.
A query that fails or returns nothing is the same as none.
"""
from collections import Counter
import json
from pathlib import Path
import sqlite3
import sys


def found(file, answer, grade):
    """The rows of an answer's query, read as grade.py reads it, or None if it fails."""
    for sql in grade.queries(answer):
        try:
            return grade.rows(file, sql)
        except (sqlite3.Error, ValueError, OverflowError) as e:
            if not grade.NOT_SQL.search(str(e)):
                break
    return None


def pair(file, first, second, grade):
    a, b = found(file, first, grade), found(file, second, grade)
    return [int(b is None), int(b == []), int(bool(a) and a == b), int(bool(a) and bool(b) and Counter(a) == Counter(b))]


def answers(file):
    rows = [json.loads(x) for x in Path(file).read_text().splitlines()]
    if len({r['id'] for r in rows}) != len(rows):
        raise SystemExit(f'an id twice in {Path(file).name}')
    return {r['id']: r['answer'] for r in rows}


if __name__ == '__main__':
    import grade
    first, second = map(answers, sys.argv[1:3])
    groups, folder = json.loads(Path(sys.argv[3]).read_text()), Path(sys.argv[4])
    if not first.keys() == second.keys() == groups.keys():
        raise SystemExit('the files answer other questions')
    out = {i: pair(folder/groups[i][0]/f'{groups[i][0]}.sqlite', first[i], second[i], grade) for i in first}
    with Path(sys.argv[5]).open('x') as f:
        json.dump(out, f)
    print(len(out), 'pairs: the second query fails in', sum(x[0] for x in out.values()), 'and returns nothing in', sum(x[1] for x in out.values()), '; the same rows in the same order in', sum(x[2] for x in out.values()),
          'and in any order in', sum(x[3] for x in out.values()), '; the same words in', sum(first[i].split() == second[i].split() for i in first))
