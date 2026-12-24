"""The counts behind the sentences that build2.py's RULES tell stock. It reads the training part alone and prints no question and no query.

usage: python3 count_form.py
"""
import json, re
from pathlib import Path

IN = Path(__file__).resolve().parent/'in'
source = json.loads((IN/'spider_raw/spider_data/train_spider.json').read_text())
rows = []
for line in (IN/'hf/sft_effort_none.jsonl').read_text().splitlines():  # the rows the LoRA was trained on
    x = source[int(json.loads(line)['id'].rsplit('-', 1)[1])]
    rows.append((x['question'].lower(), x['sql'], ' '.join(x['query'].lower().split())))

has = lambda pattern: re.compile(pattern).search
picked = lambda t: re.match(r'select (.*?) from', t).group(1)
number = lambda v: bool(v[0] or v[1][1][0])  # a column of the result that is a count, sum, average, highest or lowest
distinct = lambda s: s['select'][0] or any(v[1][1][2] for v in s['select'][1])
different = has(r'\b(different|distinct|unique)\b')
order = has(r'\b(sort\w*|alphabetic\w*|lexicographic\w*|ascending|descending|increasing|decreasing|chronological\w*|ordered|ordering|in (the )?order|order (by|of|the|them|results?|from))\b')
ids = has(r'\b(ids?|identifier\w*|identification|numbers?|codes?)\b')
returns_id = has(r'^select (distinct )?[^()]*?\b\w*id\b[^()]*? from')
counted = has(r'\b(how many|numbers?|counts?|frequency|times)\b')
returns_count = lambda s: any(3 in (v[0], v[1][1][0]) for v in s['select'][1])  # 3 is Spider's number for count()
group = has(r'\b(each|every|per)\b')


def sorted_by_shown(s):
    """Whether the value that the query sorts by is also a column of its result."""
    flat = lambda agg, v: json.dumps([v[0], [agg or v[1][0], v[1][1]], v[2]])
    return any(flat(0, o) in [flat(a, v) for a, v in s['select'][1]] for o in s['orderBy'][1])


def share(what, part, whole):
    part, whole = sum(map(bool, part)), len(whole)
    print(f'{what}: {part:,} of {whole:,} ({100*part/whole:.0f}%)')


print(f'{len(rows):,} training questions')
share('one column in the result', [len(s['select'][1]) == 1 for _, s, _ in rows], rows)
some = [r for r in rows if r[1]['limit'] == 1 and r[1]['orderBy']]
share('takes one row by sorting, and leaves out the value it sorts by', [not sorted_by_shown(s) for _, s, _ in some], some)
some = [r for r in rows if not ids(r[0])]
share('the question names no id, number or code, and the result holds an id', [returns_id(t) for _, _, t in some], some)
some = [r for r in rows if not counted(r[0])]
share('the question has no word for a count, and the result holds a count', [returns_count(s) for _, s, _ in some], some)
some = [r for r in some if 'count(' in r[2].replace(' (', '(')]
share('  the same, where the query counts to sort, to filter or to return', [returns_count(s) for _, s, _ in some], some)
some = []
for q, s, t in rows:  # plain columns whose names stand in the question as they are
    at = [q.find(re.sub(r'^t\d\.', '', c.strip()).replace('_', ' ')) for c in picked(t).replace('distinct ', '').split(',')]
    if len(at) > 1 and '(' not in picked(t) and min(at) >= 0 and len(set(at)) == len(at):
        some.append(at)
share('two or more columns named in the question, returned in its order', [x == sorted(x) for x in some], some)
some = [r for r in rows if not different(r[0])]
share('the question does not say different, distinct or unique, and the query has no DISTINCT', [not distinct(s) for _, s, _ in some], some)
some = [r for r in rows if different(r[0])]
share('the question says so, and the query has DISTINCT', [distinct(s) for _, s, _ in some], some)
share('the question says so, and the query has DISTINCT or groups', [distinct(s) or s['groupBy'] for _, s, _ in some], some)
some = [r for r in rows if not r[1]['limit'] and not order(r[0])]
share('no word for an order and no LIMIT, and the query does not sort', ['order by' not in t for _, _, t in some], some)
some = [r for r in rows if not r[1]['limit'] and order(r[0])]
share('a word for an order and no LIMIT, and the query sorts', ['order by' in t for _, _, t in some], some)
one, tie = sum(s['limit'] == 1 and bool(s['orderBy']) for _, s, _ in rows), sum(bool(has(r'=\s*\(\s*select\s+(max|min)')(t)) for _, _, t in rows)
print(f'finds the most or the least by sorting and taking one row: {one:,}; by comparing with the highest or lowest, which keeps ties: {tie:,}')
some = [r for r in rows if group(r[0]) and r[1]['groupBy'] and not r[1]['limit'] and not r[1]['having']]
share('a number for each group, and the group is in the result', [any(not number(v) for v in s['select'][1]) and any(map(number, s['select'][1])) for _, s, _ in some], some)
for what, pattern in {'merges columns': r'\|\||concat', 'rounds or converts': r'\b(round|cast)\s*\(', 'uses a LEFT JOIN': r'\bleft\b.{0,7}\bjoin\b'}.items():
    print(f'{what}: {sum(bool(re.search(pattern, t)) for _, _, t in rows)} of {len(rows):,}')
print('renames a column of the result:', sum(bool(re.search(r'\bas\b', picked(t))) for _, _, t in rows), f'of {len(rows):,}')
