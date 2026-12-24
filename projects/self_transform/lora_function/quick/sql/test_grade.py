"""usage: python3 -m unittest test_grade   (AUTHOR=folder of raunak2007/halo at b5b2ba36 also compares with the author's scoring.py)"""
import json, os, random, sys, unittest
from pathlib import Path
import grade
HERE = Path(__file__).resolve().parent; D = HERE/'spider_raw/spider_data/database'
KEY = grade.lines(HERE/'key.jsonl'); file = lambda n: D/n/f'{n}.sqlite'
class Marks(unittest.TestCase):
    def one(self, reply, gold='SELECT name, age FROM singer ORDER BY age DESC'): return grade.mark(file('concert_singer'), gold, reply)
    def test_forms(self):
        q = 'SELECT name, age FROM singer ORDER BY age DESC'
        for r in (q, q + ';', '```sql\n' + q + ';\n```', 'Here it is:\n' + q, q.lower(), q + '; SELECT 1'): self.assertTrue(self.one(r)['right'], r)
    def test_wrong(self):
        for r in ('', 'I cannot answer.', 'SELECT nothing FROM singer', 'SELECT name, age FROM singer ORDER BY age', 'SELECT name FROM singer'): self.assertFalse(self.one(r)['right'], r)
    def test_order_matters_only_when_the_key_orders(self):
        self.assertTrue(self.one('SELECT name FROM singer ORDER BY age', 'SELECT name FROM singer')['right'])
    def test_words_around_the_query(self):
        q = 'SELECT name, age FROM singer ORDER BY age DESC'
        for r in ('You can do this with a simple query: ' + q, 'I will select the names:\n' + q, '```sql\n-- with the oldest first\n' + q + '\n```', q + '\n\nThis lists every singer.', 'With this query:\n\n' + q + '\n\nThe oldest come first.'):
            m = self.one(r); self.assertEqual((m['right'], m['author']), (True, False), r)
        self.assertTrue(self.one('WITH s AS (SELECT name, age FROM singer) SELECT name, age FROM s ORDER BY age DESC')['author'])
        for r in ('SELECT nothing FROM singer EXCEPT ' + q, 'SELECT nothing FROM singer UNION ALL ' + q, 'SELECT nonesuch FROM singer EXCEPT ' + q, 'SELECT nothing FROM singer; ' + q, 'WITH s AS (SELECT nothing FROM singer) ' + q, 'SELECT nothing FROM singer WHERE age IN (' + q, 'With this: SELECT name FROM singer', 'SELECT name, age FROM (' + q): self.assertFalse(self.one(r)['right'], r)
    def test_loose(self):
        for r in ('SELECT age, name FROM singer', 'SELECT singer_id, name, country, age FROM singer', 'SELECT name, age FROM singer UNION ALL SELECT name, age FROM singer'):
            m = self.one(r); self.assertEqual((m['right'], m['loose']), (False, True), r)
        for r in ('SELECT name FROM singer', 'SELECT name, age FROM singer WHERE age > 30'): self.assertFalse(self.one(r)['loose'], r)
    def test_nothing_is_written_and_long_queries_stop(self):
        self.assertFalse(self.one("SELECT 1; DROP TABLE singer")['right']); self.assertTrue(grade.rows(file('concert_singer'), 'SELECT count(*) FROM singer')[0][0] > 0)
        old, grade.SECONDS = grade.SECONDS, 1
        try: self.assertEqual(self.one('WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM t) SELECT count(*), 1 FROM t')['why'], 'interrupted')
        finally: grade.SECONDS = old
    @unittest.skipUnless(os.environ.get('AUTHOR'), 'needs the author\'s code')
    def test_same_marks_as_the_author(self):
        sys.path.insert(0, os.environ['AUTHOR']); from ft.spider_sql.scoring import score_reply
        dev = json.loads((HERE/'spider_raw/spider_data/dev.json').read_text()); rng = random.Random(49); tried = right = ours = 0
        for k in KEY:
            other = [r['query'] for r in dev if r['db_id'] == k['db_id']]; pool = rng.sample(other, min(20, len(other))) + [k['gold']]
            replies = pool + ['```sql\n' + pool[0] + '\n```', 'The query:\n\n' + k['gold'] + ';\nDone.', k['gold'].replace('SELECT', 'SELECT DISTINCT', 1), k['gold'].split(' FROM ')[0], k['gold'].lower(), 'No.', k['gold'] + ' LIMIT 1', 'This can be done with one query: ' + k['gold'], k['gold'] + '\n\nIt returns the rows asked for.']
            for r in replies:
                a, b = score_reply(file(k['db_id']), k['gold'], r), grade.mark(file(k['db_id']), k['gold'], r)
                self.assertEqual((a.correct, a.predicted_sql), (b['author'], next(grade.queries(r), '')), (k['id'], r)); self.assertGreaterEqual(b['right'], a.correct); tried += 1; right += a.correct; ours += b['right']
        print('\nreplies compared', tried, 'right by the author', right, 'by us', ours)
if __name__ == '__main__': unittest.main()
