"""Does each written query run, and does it return anything? usage: runs.py ANSWERS.jsonl GROUPS.json DATABASES OUT.json

Anyone who reviews queries can do this without knowing the right answer, so both sides of G1 get it. It sits beside grade.py, takes the same
part of an answer as the query, and opens no key. OUT holds [fails, returns nothing] for each id.
"""
import json
from pathlib import Path
import sqlite3
import sys


def outcome(file, answer, grade):
    for sql in grade.queries(answer):
        try:
            return [0, int(not grade.rows(file, sql))]
        except (sqlite3.Error, ValueError, OverflowError) as e:
            if not grade.NOT_SQL.search(str(e)):
                break
    return [1, 0]


if __name__ == '__main__':
    import grade
    groups, folder = json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3])
    said = [json.loads(x) for x in Path(sys.argv[1]).read_text().splitlines()]
    out = {r['id']: outcome(folder/groups[r['id']][0]/f"{groups[r['id']][0]}.sqlite", r['answer'], grade) for r in said}
    Path(sys.argv[4]).write_text(json.dumps(out))
    print(len(out), 'queries,', sum(a for a, _ in out.values()), 'fail,', sum(b for _, b in out.values()), 'return nothing')
