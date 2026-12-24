"""Row 49, stage 1, by 1B: 128 Spider dev questions, three solved examples from the author's training rows, and the key.

Order is the SHA-256 of 'g4 row 49 stage 1' and the row's id. A question is skipped if one with the same gold query on the same database is
already in, because Spider asks most queries twice in other words. Prompts are rebuilt here from the raw databases and must equal the author's.
"""
from hashlib import sha256
import json, re, sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW, HF = HERE/'spider_raw/spider_data', HERE/'hf'
SALT, COUNT = 'g4 row 49 stage 1', 128
SYSTEM = 'You write one SQLite query that answers the question over the database below. Reply with the query only.'
# Passed over because the published query does not answer its own question. Decided by reading, before any model run. A wrong example would handicap stock.
WRONG = {'spider-train-2499': 'asks for all movies with the lowest average and returns one'}
SHORT = 500  # characters in an example's tables and question. Twenty of the model's 24 layers see only the latest 1,024 tokens, so long examples slide out of view.
lines = lambda p: [json.loads(x) for x in p.read_text().splitlines()]
place = lambda i: sha256(f'{SALT}|{i}'.encode()).hexdigest()
flat = lambda s: ' '.join(s.split())
db = lambda name: RAW/'database'/name/f'{name}.sqlite'

def schema(name):
    con = sqlite3.connect(f'file:{db(name)}?mode=ro', uri=True); con.text_factory = lambda b: b.decode('utf-8', 'replace')
    rows = con.execute("select sql from sqlite_master where type='table' and sql is not null and name <> 'sqlite_sequence' order by rowid").fetchall(); con.close()
    return ';\n'.join(r[0].strip() for r in rows) + ';'

def user(name, question): return f'Database schema:\n{schema(name)}\n\nQuestion: {question}'

def main():
    dev, raw = lines(HF/'spider_dev.jsonl'), json.loads((RAW/'dev.json').read_text())
    assert len(dev) == len(raw) == 1034
    for i, (d, r) in enumerate(zip(dev, raw)):
        assert (d['id'], d['db_id'], d['question'], d['answer']) == (f'spider-dev-{i}', r['db_id'], user(r['db_id'], r['question']), flat(r['query'])), d['id']
    chosen, seen = [], set()
    for d in sorted(dev, key=lambda d: place(d['id'])):
        same = d['db_id'], flat(d['answer']).lower().rstrip(';')
        if same not in seen and len(chosen) < COUNT: seen.add(same); chosen.append(d)
    train = sorted(lines(HF/'sft_effort_none.jsonl'), key=lambda r: place(r['id']))
    source = json.loads((RAW/'train_spider.json').read_text())
    for r in train:  # the rows name no database, so take it from Spider's own row of that number, and check the text agrees
        o = source[int(r['id'].rsplit('-', 1)[1])]; r['db_id'] = o['db_id']
        assert r['messages'][1]['content'].endswith('Question: ' + o['question']) and r['messages'][2]['content'] == flat(o['query']), r['id']
    join, group, nest = (re.compile(p, re.I) for p in (r'\bjoin\b', r'\bgroup by\b', r'\(\s*select\b|\b(except|intersect|union)\b'))
    kinds = [lambda q: not (join.search(q) or group.search(q) or nest.search(q)), lambda q: join.search(q) and group.search(q) and not nest.search(q), lambda q: nest.search(q)]
    shown, used = [], set()
    for want in kinds:  # one plain query, one that joins and groups, one with a query inside or a set operation; three databases
        for r in train:
            s, u, a = r['messages']
            if r['id'] not in WRONG and r['db_id'] not in used and len(u['content']) <= SHORT and want(a['content']):
                assert s['content'] == SYSTEM and [m['role'] for m in r['messages']] == ['system', 'user', 'assistant']
                used.add(r['db_id']); shown.append(dict(id=r['id'], db_id=r['db_id'], question=u['content'], answer=a['content'])); break
    assert len(chosen) == COUNT and len(shown) == 3 and not used & {d['db_id'] for d in dev}
    out = lambda name, rows: (HERE/name).write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    out('requests.jsonl', [dict(id=d['id'], messages=[dict(role='system', content=SYSTEM), dict(role='user', content=d['question'])]) for d in chosen])
    out('examples.jsonl', [dict(question=x['question'], thought=None, answer=x['answer']) for x in shown])
    out('key.jsonl', [dict(id=d['id'], db_id=d['db_id'], gold=d['answer']) for d in chosen])
    print(len(chosen), 'questions on', len({d['db_id'] for d in chosen}), 'databases;', len({(d['db_id'], flat(d['answer']).lower()) for d in dev}), 'different queries in all 1,034')
    for x in shown: print(x['id'], x['db_id'], '|', x['question'].rsplit('Question: ', 1)[1], '|', x['answer'])

if __name__ == '__main__': main()
