"""ground_count.py on a made-up database, key and answers. No answer of the test is opened. usage: python3 test_ground_count.py"""
import contextlib
from fractions import Fraction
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
    def run_it(self, both, fast=None, cut=(), lengths=None, lose=None, spoil=None, published=None, base=lambda n: 'd', records=lambda rows: rows, run=None):
        """both and fast name one kind of answer for each question. `cut` holds the places whose thought never closed, `lose` one whose thought is gone. base names a question's database, `records` changes the thoughts' records, and `run` stands in for main."""
        fast = fast or ['right']*len(both)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            names = sorted({base(n) for n in range(len(both))})
            for name in names:
                (root/'data'/name).mkdir(parents=True)
                con = sqlite3.connect(root/f'data/{name}/{name}.sqlite')
                con.executescript("CREATE TABLE t(name, age); INSERT INTO t VALUES ('SECRET', 1), ('b', 2), ('c', 3);")
                con.close()
            ids = [f'hidden-{n}' for n in range(len(both))]
            log = lambda file, rows: file.write_text(''.join(json.dumps(r) + '\n' for r in rows))
            log(root/'key.jsonl', [dict(id=i, db_id=base(n), gold=GOLD) for n, i in reversed(list(enumerate(ids)))])
            for arm, kinds in (('both', both), ('fast', fast)):
                (root/arm).mkdir()
                log(root/arm/'answers.jsonl', [dict(id=i, answer=KINDS[k], ended=True, steps=1, prompt_tokens=700, answer_tokens=30,
                    think=dict(started=arm == 'both', closed=arm == 'both' and n not in cut, tokens=(lengths or (lambda n: n % 7))(n))) for n, (i, k) in enumerate(zip(ids, kinds))])
            log(root/'both/private.jsonl', records([dict(id=i, text='' if n == lose else 'SECRET') for n, i in enumerate(ids)]))
            sql = root/'sql'
            sql.mkdir()
            (sql/'GRADER.sha256').write_text(f"{g.sha(root/'key.jsonl')}  key.jsonl\n{g.sha(g.grade.__file__)}  grade.py\n")
            (sql/'ANSWERS2.sha256').write_text(''.join(f"{g.sha(root/a/'answers.jsonl')}  quick-sql2/{a}/answers.jsonl\n" for a in ('both', 'fast')))
            (sql/'DATABASES.sha256').write_text(''.join(f"{g.sha(root/f'data/{n}/{n}.sqlite')}  {n}/{n}.sqlite\n" for n in names))
            if spoil:
                with (root/spoil).open('a') as f:
                    f.write('\n')
            totals = lambda kinds: (kinds.count('right'), kinds.count('right') + kinds.count('form'))
            before, shown, check = (g.SQL, g.PUBLISHED, g.grade.pinned), io.StringIO(), g.grade.pinned
            g.SQL, g.PUBLISHED = sql, published or dict(both=totals(both), fast=totals(fast))
            g.grade.pinned = lambda folder, names: check(folder, names, sql/'DATABASES.sha256')
            try:
                with contextlib.redirect_stdout(shown):
                    out = (run or g.main)(*(root/x for x in ('both', 'fast', 'key.jsonl', 'data')))
            finally:
                g.SQL, g.PUBLISHED, g.grade.pinned = before
            self.assertFalse(any(x in shown.getvalue() for x in ('hidden', 'SECRET', 'SELECT', 'nonesuch', 'base-')))
            return out

    def test_every_wrong_answer_is_sorted_once(self):
        kinds = ['wrong']*7 + ['form']*3 + ['fails']*2 + ['nothing']*4 + ['words'] + ['right']*63  # 80 questions
        out = self.run_it(kinds, cut=(0, 10, 79))  # one wrong, one that fails, one right
        self.assertEqual(out['all']['wrong'], dict(all=17, thought_or_answer_unfinished=2, finished_but_fails=2, finished_but_returns_nothing=4, eligible=9, eligible_and_rows_differ_from_fast=9, eligible_and_right_under_the_loose_grader=3))
        self.assertEqual(out['all']['right'], dict(all=63, thought_or_answer_unfinished=1, finished_but_fails=0, finished_but_returns_nothing=0, eligible=62, eligible_and_rows_differ_from_fast=0))
        self.assertEqual((out['first_64']['answers'], out['first_64']['wrong']['eligible'], out['first_64']['right']['eligible']), (64, 9, 47))
        self.assertEqual(out['all']['tokens'], dict(all=80*730 + sum(n % 7 for n in range(80)), eligible=71*730 + sum(n % 7 for n in [*range(1, 10), *range(17, 79)])))
        self.assertEqual(out['all']['minutes']['eligible'], round(out['all']['tokens']['eligible']*.0471/60, 1))
        self.assertEqual((out['all']['auc']['rows_differ_from_fast'], out['said']), (1., 'gone: an ordinary signal already finds them'))

    def test_verdicts_come_from_the_first_64(self):
        ground = ['wrong']*8 + ['right']*56
        shared = ['wrong']*8 + ['right']*56  # fast makes the same mistakes, so its rows don't show them
        self.assertEqual(self.run_it(ground, shared)['said'], 'ground: one screen may be planned')
        self.assertEqual(self.run_it(ground, shared, lose=5)['said'], 'gone: thoughts are missing')
        self.assertEqual(self.run_it(ground, shared, lengths=lambda n: 99 - n)['said'], 'gone: an ordinary signal already finds them')
        late = ['wrong']*5 + ['right']*59 + ['wrong']*9
        out = self.run_it(late, late)
        self.assertEqual((out['all']['wrong']['eligible'], out['said']), (14, 'gone: too few'))
        self.assertEqual(self.run_it(['wrong']*59 + ['right']*5, ['wrong']*64)['said'], 'gone: too few')
        self.assertEqual(self.run_it(['right']*64)['all']['auc'], dict(length_of_thought=None, rows_differ_from_fast=None, rows_differ_then_length=None))

    def test_auc(self):
        """Half of the wrong ones differ from fast and a quarter of the right ones: .5 + (.5 - .25)/2."""
        out = self.run_it(['wrong']*8 + ['right']*56, ['wrong']*4 + ['other']*4 + ['fails']*7 + ['nothing']*7 + ['right']*42)
        self.assertEqual(out['all']['auc']['rows_differ_from_fast'], .625)

    def test_two_weak_signals_together(self):
        """1B's point: alone neither reaches .90, but rows first and then length do. 6 of 8 wrong and 8 of 56 right differ from fast."""
        long = [50]*6 + [100]*2 + [10]*8 + [80]*10 + [20]*38
        out = self.run_it(['wrong']*8 + ['right']*56, ['right']*6 + ['wrong']*2 + ['wrong']*8 + ['right']*48, lengths=long.__getitem__)
        found = out['first_64']
        self.assertEqual(found['auc'], dict(length_of_thought=round((6*46 + 2*56)/448, 4), rows_differ_from_fast=round(.5 + (6/8 - 8/56)/2, 4), rows_differ_then_length=round((6*56 + 2*48)/448, 4)))
        self.assertLess(max(found['auc']['length_of_thought'], found['auc']['rows_differ_from_fast']), .9)
        self.assertEqual(out['said'], 'gone: an ordinary signal already finds them')

    def test_caught(self):
        for score, wrong, budget, right in (([3, 2, 2, 2, 1], [1, 1, 0, 0, 1], 2, Fraction(4, 3)), ([1, 2, 3], [1, 0, 1], 1, 1), ([5, 5, 5, 5], [1, 0, 0, 1], 2, 1),
                                            ([(True, 1), (False, 9), (True, 2)], [0, 1, 1], 1, 1), ([1, 2], [1, 1], 0, 0), ([1, 2], [1, 0], 2, 1)):
            self.assertEqual(g.caught(score, wrong, budget), right)

    def test_room(self):
        """16 of 64 are reviewed. The length ranks 8 right ones first and then all 8 wrong ones: an AUC of .857, and nothing left to catch."""
        kinds = ['wrong']*8 + ['right']*56
        out = self.run_it(kinds, kinds, lengths=lambda n: 50 if n < 8 else 100 if n < 16 else 10)
        found = out['first_64']
        self.assertEqual((found['budget'], found['auc']['length_of_thought'], found['wrong_in_the_budget']), (16, .8571, dict(length_of_thought=8, rows_differ_from_fast=2, rows_differ_then_length=8)))
        self.assertEqual((found['room'], out['said']), (0, 'gone: no room at the budget'))
        near = self.run_it(kinds, kinds, lengths=lambda n: 50 if n < 6 else 1 if n < 8 else 100 if n < 16 else 10)  # two wrong answers are out of reach
        self.assertEqual((near['first_64']['room'], near['said']), (2, 'ground: one screen may be planned'))
        six = ['wrong']*6 + ['right']*58  # 1B's case: wrong ones at ranks 1 to 5 and 64, and fast agrees everywhere
        swap = self.run_it(six, six, lengths=lambda n: 0 if n == 5 else 100 - n)
        self.assertEqual((swap['first_64']['auc'], swap['first_64']['wrong_in_the_budget']['length_of_thought']), (dict(length_of_thought=.8333, rows_differ_from_fast=.5, rows_differ_then_length=.8333), 5))
        self.assertEqual((swap['first_64']['room'], swap['said']), (1, 'gone: no room at the budget'))
        many = self.run_it(['wrong']*32 + ['right']*32, ['wrong']*32 + ['right']*32, lengths=lambda n: n % 2)
        self.assertEqual((many['first_64']['wrong_in_the_budget']['length_of_thought'], many['first_64']['room']), (8, 8))  # the budget is smaller than the wrong ones
        cut = self.run_it(kinds, kinds, cut=(8, 9, 10))
        self.assertEqual(cut['first_64']['budget'], 15)  # a quarter of the 61 eligible, rounded down

    def test_databases(self):
        out = self.run_it(['wrong']*8 + ['right']*72, ['wrong']*8 + ['right']*72, cut=(0,), base=lambda n: f'base-{n//5}')
        self.assertEqual((out['first_64']['databases_of_eligible'], out['first_64']['most_eligible_wrong_in_one_database']), (13, 4))  # one of the first five is not eligible
        self.assertEqual(out['all']['databases_of_eligible'], 16)

    def test_a_tie_is_not_broken_by_the_key(self):
        """The script lists the wrong answers first. Tied with right ones, they must not come first in the top quarter: a stable sort would catch all 8."""
        kinds = ['wrong']*8 + ['right']*56
        found = self.run_it(kinds, kinds, lengths=lambda n: 5)['first_64']
        self.assertEqual((found['budget'], set(found['wrong_in_the_budget'].values()), found['room']), (16, {2.}, 6))
        found = self.run_it(kinds, kinds, lengths=lambda n: 9 if 8 <= n < 16 else 5 if n < 32 else 1)['first_64']  # 8 right ones on top, then 8 wrong tied with 16 right
        self.assertEqual((found['wrong_in_the_budget']['length_of_thought'], found['room']), (2.67, 5.33))
        score, wrong = [2, 2, 1, 2, 3], [1, 1, 1, 0, 0]
        for turn in range(5):
            self.assertEqual(g.caught(score[turn:] + score[:turn], wrong[turn:] + wrong[:turn], 2), Fraction(2, 3))

    def test_same(self):
        one = lambda *rows: dict(rows=list(rows), sql='SELECT 1 ORDER BY 1')
        self.assertTrue(g.same(one((1, 'a'), (2, 'b')), one((2, 'b'), (1, 'a'))))  # the order of rows never counts
        self.assertFalse(g.same(one((1, 'a')), one(('a', 1))))
        self.assertFalse(g.same(one((1,)), one((1,), (1,))))
        self.assertFalse(g.same(one((1,)), dict(rows=None, sql='')))
        self.assertFalse(g.same(dict(rows=None, sql=''), dict(rows=None, sql='')))

    def test_the_records_of_the_thoughts(self):
        kinds = ['wrong']*8 + ['right']*56
        for change in (lambda r: r + [r[3]], lambda r: r + [dict(id='hidden-99', text='x')], lambda r: r[:-1] + [r[0]]):
            with self.assertRaisesRegex(SystemExit, '^a thought occurs twice or belongs to no answer$'):
                self.run_it(kinds, kinds, records=change)
        for text in (' \n', None, 7, ['x']):
            self.assertEqual(self.run_it(kinds, kinds, records=lambda r: r[:-1] + [r[-1] | dict(text=text)])['said'], 'gone: thoughts are missing')
        self.assertEqual(self.run_it(kinds, kinds, records=lambda r: r[:-1])['said'], 'gone: thoughts are missing')

    def test_an_error_names_nothing(self):
        """A database that isn't the pinned one, and a missing file. The grader's own error names the database."""
        kinds, shown = ['wrong']*8 + ['right']*56, []

        def spoiled(change):
            def run(*paths):
                change(paths)
                errors = io.StringIO()
                with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as stop:
                    g.command(map(str, paths))
                shown.append(str(stop.exception) + errors.getvalue())
                self.assertIsInstance(stop.exception.code, str)  # Python prints it and exits with 1
                self.assertTrue(stop.exception.__suppress_context__)
            return run

        def touch(paths):
            with (paths[3]/'base-0/base-0.sqlite').open('ab') as f:
                f.write(b' ')
        for change in (touch, lambda paths: (paths[0]/'answers.jsonl').unlink()):
            self.run_it(kinds, kinds, base=lambda n: f'base-{n//32}', run=spoiled(change))
        self.assertEqual(len(set(shown)), 1)
        self.assertTrue(shown[0].startswith('stopped by an unexpected error') and 'base-' not in shown[0] and 'jsonl' not in shown[0])

    def test_refusals(self):
        kinds = ['wrong']*8 + ['right']*56
        for bad in (dict(spoil='both/answers.jsonl'), dict(spoil='fast/answers.jsonl'), dict(spoil='key.jsonl'), dict(published=dict(both=(57, 57), fast=(64, 64)))):
            with self.assertRaises(SystemExit):
                self.run_it(kinds, **bad)


if __name__ == '__main__':
    unittest.main()
