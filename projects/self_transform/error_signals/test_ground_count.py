"""ground_count.py on a made-up database, key and answers. No answer of the test is opened. usage: python3 test_ground_count.py"""
import contextlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import ground_count as g

GOLD, EXTRA = 'SELECT name FROM t', 'SELECT name, age FROM t'
KINDS = dict(right=GOLD, form=EXTRA, wrong='SELECT age FROM t', other='SELECT name FROM t WHERE age > 1', fails='SELECT nonesuch FROM t', nothing='SELECT name FROM t WHERE age > 9', words='I cannot say.')


class Count(unittest.TestCase):
    def run_it(self, both, fast=None, cut=(), lengths=None, lose=None, spoil=None, published=None):
        """both and fast name one kind of answer for each question. `cut` holds the places whose thought never closed, `lose` one whose thought is gone."""
        fast = fast or ['right']*len(both)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'data/d').mkdir(parents=True)
            con = sqlite3.connect(root/'data/d/d.sqlite')
            con.executescript("CREATE TABLE t(name, age); INSERT INTO t VALUES ('SECRET', 1), ('b', 2), ('c', 3);")
            con.close()
            ids = [f'hidden-{n}' for n in range(len(both))]
            log = lambda file, rows: file.write_text(''.join(json.dumps(r) + '\n' for r in rows))
            log(root/'key.jsonl', [dict(id=i, db_id='d', gold=GOLD) for i in reversed(ids)])
            for arm, kinds in (('both', both), ('fast', fast)):
                (root/arm).mkdir()
                log(root/arm/'answers.jsonl', [dict(id=i, answer=KINDS[k], ended=True, steps=1, prompt_tokens=700, answer_tokens=30,
                    think=dict(started=arm == 'both', closed=arm == 'both' and n not in cut, tokens=(lengths or (lambda n: n % 7))(n))) for n, (i, k) in enumerate(zip(ids, kinds))])
            log(root/'both/private.jsonl', [dict(id=i, text='' if n == lose else 'SECRET') for n, i in enumerate(ids)])
            sql = root/'sql'
            sql.mkdir()
            (sql/'GRADER.sha256').write_text(f"{g.sha(root/'key.jsonl')}  key.jsonl\n{g.sha(g.grade.__file__)}  grade.py\n")
            (sql/'ANSWERS2.sha256').write_text(''.join(f"{g.sha(root/a/'answers.jsonl')}  quick-sql2/{a}/answers.jsonl\n" for a in ('both', 'fast')))
            (sql/'DATABASES.sha256').write_text(f"{g.sha(root/'data/d/d.sqlite')}  d/d.sqlite\n")
            if spoil:
                with (root/spoil).open('a') as f:
                    f.write('\n')
            totals = lambda kinds: (kinds.count('right'), kinds.count('right') + kinds.count('form'))
            before, shown, check = (g.SQL, g.PUBLISHED, g.grade.pinned), io.StringIO(), g.grade.pinned
            g.SQL, g.PUBLISHED = sql, published or dict(both=totals(both), fast=totals(fast))
            g.grade.pinned = lambda folder, names: check(folder, names, sql/'DATABASES.sha256')
            try:
                with contextlib.redirect_stdout(shown):
                    out = g.main(root/'both', root/'fast', root/'key.jsonl', root/'data')
            finally:
                g.SQL, g.PUBLISHED, g.grade.pinned = before
            self.assertFalse(any(x in shown.getvalue() for x in ('hidden', 'SECRET', 'SELECT', 'nonesuch')))
            return out

    def test_every_wrong_answer_is_sorted_once(self):
        kinds = ['wrong']*7 + ['form']*3 + ['fails']*2 + ['nothing']*4 + ['words'] + ['right']*63  # 80 questions
        out = self.run_it(kinds, cut=(0, 10, 79))  # one wrong, one that fails, one right
        self.assertEqual(out['all']['wrong'], dict(all=17, thought_or_answer_unfinished=2, finished_but_fails=2, finished_but_returns_nothing=4, left=9, left_and_rows_differ_from_fast=9, left_and_wrong_in_form_only=3))
        self.assertEqual(out['all']['right'], dict(all=63, thought_or_answer_unfinished=1, finished_but_fails=0, finished_but_returns_nothing=0, left=62, left_and_rows_differ_from_fast=0))
        self.assertEqual((out['first_64']['answers'], out['first_64']['wrong']['left'], out['first_64']['right']['left']), (64, 9, 47))
        self.assertEqual(out['all']['tokens_at_least'], 80*730 + sum(n % 7 for n in range(80)))
        self.assertEqual((out['all']['auc']['rows_differ_from_fast'], out['said']), (1., 'gone: an ordinary signal already finds them'))

    def test_verdicts_come_from_the_first_64(self):
        ground = ['wrong']*8 + ['right']*56
        shared = ['wrong']*8 + ['right']*56  # fast makes the same mistakes, so its rows don't show them
        self.assertEqual(self.run_it(ground, shared)['said'], 'ground: one screen may be planned')
        self.assertEqual(self.run_it(ground, shared, lose=5)['said'], 'gone: thoughts are missing')
        self.assertEqual(self.run_it(ground, shared, lengths=lambda n: 99 - n)['said'], 'gone: an ordinary signal already finds them')
        late = ['wrong']*5 + ['right']*59 + ['wrong']*9
        out = self.run_it(late, late)
        self.assertEqual((out['all']['wrong']['left'], out['said']), (14, 'gone: too few'))
        self.assertEqual(self.run_it(['wrong']*59 + ['right']*5, ['wrong']*64)['said'], 'gone: too few')
        self.assertEqual(self.run_it(['right']*64)['all']['auc'], dict(length_of_thought=None, rows_differ_from_fast=None))

    def test_auc(self):
        """Half of the wrong ones differ from fast and a quarter of the right ones: .5 + (.5 - .25)/2."""
        out = self.run_it(['wrong']*8 + ['right']*56, ['wrong']*4 + ['other']*4 + ['fails']*7 + ['nothing']*7 + ['right']*42)
        self.assertEqual(out['all']['auc']['rows_differ_from_fast'], .625)

    def test_same(self):
        one = lambda rows, sql='SELECT 1': dict(rows=rows, sql=sql)
        up, down = [(1,), (2,)], [(2,), (1,)]
        self.assertTrue(g.same(one(up), one(down)))
        self.assertTrue(g.same(one(up, 'x ORDER BY y'), one(down)))
        self.assertFalse(g.same(one(up, 'x ORDER BY y'), one(down, 'x order  by y')))
        self.assertFalse(g.same(one(up), one(up + up)))
        self.assertFalse(g.same(one(None), one(None)))

    def test_refusals(self):
        kinds = ['wrong']*8 + ['right']*56
        for bad in (dict(spoil='both/answers.jsonl'), dict(spoil='fast/answers.jsonl'), dict(spoil='key.jsonl'), dict(published=dict(both=(57, 57), fast=(64, 64)))):
            with self.assertRaises(SystemExit):
                self.run_it(kinds, **bad)


if __name__ == '__main__':
    unittest.main()
