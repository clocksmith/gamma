"""Sixteen made-up questions, for record.py's first meeting with the real model. usage: practice.py OUT. Nothing here comes from Spider.

Four made-up databases with four questions each, in the form of the real prompts. One has tables near the draw's limit of 3,000 characters, so the
longest prompt and the memory are like the real run's. The three solved examples are made up too. The marks only show that the grader and runs.py can read the answers.
Nothing is fitted or decided on them.
"""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys

SYSTEM = 'You write one SQLite query that answers the question over the database below. Reply with the query only.'
MARK = '\n\nQuestion: '
ONE = {
    'kites': (['CREATE TABLE maker (maker_id INTEGER PRIMARY KEY, name TEXT, town TEXT)', 'CREATE TABLE kite (kite_id INTEGER PRIMARY KEY, maker_id INTEGER, colour TEXT, span_cm INTEGER, FOREIGN KEY (maker_id) REFERENCES maker(maker_id))'],
              dict(maker=[(1, 'Orla', 'Fenwick'), (2, 'Tam', 'Dunmere'), (3, 'Bea', 'Fenwick')], kite=[(1, 1, 'red', 120), (2, 1, 'blue', 95), (3, 2, 'red', 210), (4, 3, 'green', 80)]),
              [('How many red kites are there?', "SELECT count(*) FROM kite WHERE colour = 'red'"), ('What are the names of the makers from Fenwick?', "SELECT name FROM maker WHERE town = 'Fenwick'"),
               ('What is the name of the maker of the widest kite?', 'SELECT T1.name FROM maker AS T1 JOIN kite AS T2 ON T1.maker_id = T2.maker_id ORDER BY T2.span_cm DESC LIMIT 1'),
               ('Which makers have made more than one kite? Give their names.', 'SELECT T1.name FROM maker AS T1 JOIN kite AS T2 ON T1.maker_id = T2.maker_id GROUP BY T1.maker_id HAVING count(*) > 1')]),
    'lighthouse': (['CREATE TABLE keeper (id INTEGER PRIMARY KEY, name TEXT, born INTEGER)', 'CREATE TABLE tower (id INTEGER PRIMARY KEY, name TEXT, height_m REAL, lit INTEGER)', 'CREATE TABLE watch (keeper_id INTEGER, tower_id INTEGER, nights INTEGER)'],
                   dict(keeper=[(1, 'Ines', 1851), (2, 'Rolf', 1866), (3, 'Mabel', 1840)], tower=[(1, 'North Skerry', 31.5, 1848), (2, 'Gull Point', 18.0, 1870), (3, 'Old Anvil', 24.2, 1839)], watch=[(1, 1, 200), (1, 2, 40), (2, 2, 310)]),
                   [('What is the average height of the towers?', 'SELECT avg(height_m) FROM tower'), ('List the names of the towers from the tallest to the shortest.', 'SELECT name FROM tower ORDER BY height_m DESC'),
                    ('Which keepers have never kept a watch? Show their names.', 'SELECT name FROM keeper WHERE id NOT IN (SELECT keeper_id FROM watch)'),
                    ('For each keeper who kept a watch, show the name and the total number of nights.', 'SELECT T1.name, sum(T2.nights) FROM keeper AS T1 JOIN watch AS T2 ON T1.id = T2.keeper_id GROUP BY T1.id')]),
    'seedbank': (['CREATE TABLE seed (code TEXT PRIMARY KEY, plant TEXT, grams REAL, harvested INTEGER)', 'CREATE TABLE loan (code TEXT, farm TEXT, grams REAL)'],
                 dict(seed=[('A1', 'barley', 500, 2019), ('A2', 'rye', 120, 2021), ('B1', 'barley', 80, 2022), ('C3', 'flax', 40, 2018)], loan=[('A1', 'Hill Farm', 50), ('A1', 'Low Farm', 25), ('C3', 'Hill Farm', 5)]),
                 [('How many different plants are in the bank?', 'SELECT count(DISTINCT plant) FROM seed'), ('What are the codes of seeds harvested after 2020?', 'SELECT code FROM seed WHERE harvested > 2020'),
                  ('Which farm borrowed the most grams in total?', 'SELECT farm FROM loan GROUP BY farm ORDER BY sum(grams) DESC LIMIT 1'), ('What plants were lent to Hill Farm?', "SELECT T1.plant FROM seed AS T1 JOIN loan AS T2 ON T1.code = T2.code WHERE T2.farm = 'Hill Farm'")]),
    'harbour': ([f'CREATE TABLE {n} (\n    {n}_id INTEGER PRIMARY KEY,\n    {n}_name VARCHAR(80) NOT NULL,\n    recorded_on DATE,\n    berth_number INTEGER,\n    tonnage_recorded REAL,\n    remarks TEXT,\n    FOREIGN KEY (berth_number) REFERENCES berth(berth_id)\n)'
                 for n in ('berth', 'pilot', 'tugboat', 'cargo_ship', 'crane', 'warehouse', 'customs_visit', 'fishing_boat', 'repair_order', 'fuel_delivery')],
                dict(cargo_ship=[(1, 'Marigold', '2020-03-01', 2, 4100.0, ''), (2, 'Plover', '2021-07-12', 1, 900.5, ''), (3, 'Sextant', '2021-09-30', 2, 7200.0, '')], pilot=[(1, 'Ada', '2019-01-01', 1, 0, ''), (2, 'Joss', '2020-01-01', 2, 0, '')],
                     berth=[(1, 'East', None, None, None, ''), (2, 'West', None, None, None, '')]),
                [('What are the names of the cargo ships with a recorded tonnage above 1000?', 'SELECT cargo_ship_name FROM cargo_ship WHERE tonnage_recorded > 1000'), ('How many pilots are there?', 'SELECT count(*) FROM pilot'),
                 ('Show the name of each berth and the number of cargo ships at it.', 'SELECT T1.berth_name, count(*) FROM berth AS T1 JOIN cargo_ship AS T2 ON T1.berth_id = T2.berth_number GROUP BY T1.berth_id'),
                 ('What is the name of the cargo ship that was recorded last?', 'SELECT cargo_ship_name FROM cargo_ship ORDER BY recorded_on DESC LIMIT 1')])}
SOLVED = [
    ('Database schema:\nCREATE TABLE bakery (bakery_id INTEGER PRIMARY KEY, name TEXT, street TEXT, opened INTEGER);\nCREATE TABLE loaf (loaf_id INTEGER PRIMARY KEY, bakery_id INTEGER, flour TEXT, price REAL, sold INTEGER);', 'What are the names of bakeries opened before 1990?', 'SELECT name FROM bakery WHERE opened < 1990'),
    ('Database schema:\nCREATE TABLE choir (choir_id INTEGER PRIMARY KEY, name TEXT, city TEXT);\nCREATE TABLE singer_in_choir (singer_id INTEGER, choir_id INTEGER, voice TEXT, joined INTEGER);', 'Show the name of each choir and its number of singers.', 'SELECT T1.name, count(*) FROM choir AS T1 JOIN singer_in_choir AS T2 ON T1.choir_id = T2.choir_id GROUP BY T1.choir_id'),
    ('Database schema:\nCREATE TABLE trail (trail_id INTEGER PRIMARY KEY, name TEXT, km REAL, region TEXT);\nCREATE TABLE closure (trail_id INTEGER, reason TEXT, year INTEGER);', 'Which trails have never been closed? List the names.', 'SELECT name FROM trail WHERE trail_id NOT IN (SELECT trail_id FROM closure)')]


def main(rules):
    out = Path(sys.argv[1])
    (out/'databases').mkdir(parents=True)
    asks, key, groups, pins = [], [], {}, []
    for d, (tables, held, questions) in ONE.items():
        file = out/'databases'/d/f'{d}.sqlite'
        file.parent.mkdir()
        con = sqlite3.connect(file)
        for t in tables:
            con.execute(t)
        for t, rows in held.items():
            con.executemany(f'INSERT INTO {t} VALUES ({", ".join("?"*len(rows[0]))})', rows)
        con.commit()
        con.close()
        pins.append(f'{sha256(file.read_bytes()).hexdigest()}  {d}/{d}.sqlite\n')
        for n, (question, gold) in enumerate(questions):
            asks.append(dict(id=f'{d}-{n}', messages=[dict(role='system', content=SYSTEM), dict(role='user', content='Database schema:\n' + ';\n'.join(tables) + ';\n\n' + rules + MARK + question)]))
            key.append(dict(id=f'{d}-{n}', db_id=d, gold=gold))
            groups[f'{d}-{n}'] = [d, f'{d}|{n:02d}']
    text = lambda items: ''.join(json.dumps(x) + '\n' for x in items)
    (out/'practice-requests.jsonl').write_text(text(asks))
    (out/'practice-examples.jsonl').write_text(text(dict(question=t + MARK + q, thought=None, answer=a) for t, q, a in SOLVED))
    (out/'practice-key.jsonl').write_text(text(key))
    (out/'practice-groups.json').write_text(json.dumps(groups))
    (out/'DATABASES.sha256').write_text(''.join(sorted(pins, key=lambda x: x[66:])))
    print(len(asks), 'questions, longest tables', max(len(';\n'.join(t)) for t, _, _ in ONE.values()), 'characters')


if __name__ == '__main__':
    import build2
    main(build2.RULES)
