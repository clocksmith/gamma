import json
import unittest

from grade import grade, right
import make
import neighbors


class Operations(unittest.TestCase):
    def test_answers_worked_by_hand(self):
        want = {'reverse': 'b aAba', 'count': '2', 'pick': 'b', 'find': '1', 'distinct': '4', 'hyphens': 'a-b-A-a- -b', 'once': 'A ',
                'second': 'ab', 'triples': 'Abab a', 'odd_even': 'aA bab', 'drop_like': 'aAa ', 'after': 'b '}
        s = 'abAa b'
        self.assertEqual({k: f(s, 'a', 2) for k, (_, _, f) in make.OPS.items()}, want)

    def test_edges(self):
        self.assertEqual(make.after('aaab', 'a'), 'aab')
        self.assertEqual(make.after('bca', 'a'), '')
        self.assertEqual(make.triples('abcdefgh'), 'cbafedgh')
        self.assertEqual(make.second('aaaa'), 'a')

    def test_grid(self):
        rows, key = make.draw('test')
        self.assertEqual((len(rows), len({r['ask'] for r in rows}), len(key)), (240, 240, 240))
        self.assertEqual(sum(v['new'] for v in key.values()), 120)
        for r in rows:
            s = json.loads(r['ask'].split('\n')[0][6:])
            self.assertEqual(len(s), int(r['id'].split('-')[1]))


class Neighbors(unittest.TestCase):
    def test_programs_print_what_the_key_says(self):
        import contextlib
        import io
        rows, key = neighbors.draw('test')
        self.assertEqual((len(rows), len({r['ask'] for r in rows})), (60, 60))
        for r in rows:
            if r['id'].startswith('code'):
                shown = io.StringIO()
                with contextlib.redirect_stdout(shown):
                    exec(r['ask'].split('```python\n')[1].split('```')[0], {})
                self.assertEqual(shown.getvalue().strip(), key[r['id']]['answer'])


class Grade(unittest.TestCase):
    def test_reads_the_string_and_notes_the_format(self):
        self.assertEqual(right('"a b "', 'a b '), (True, True))
        self.assertEqual(right('a b ', 'a b '), (True, False))
        self.assertEqual(right('7', '7'), (True, False))
        self.assertEqual(right('```json\n"ab"\n```', 'ab'), (True, False))
        self.assertEqual(right('""', ''), (True, True))
        self.assertEqual(right('"ab"', 'a'), (False, False))
        self.assertEqual(right('', ''), (False, False))
        self.assertEqual(right('\n', ''), (False, False))
        self.assertEqual(right('{"a": 1}', {'a': 1}), (True, True))
        self.assertEqual(right('{"a": "1"}', {'a': 1}), (False, False))
        self.assertEqual(right('The answer is "ab"', 'ab'), (False, False))

    def test_needs_every_question_once(self):
        rows, key = make.draw('test')
        a = [dict(id=r['id'], answer=json.dumps(key[r['id']]['answer']), steps=1, ended=True, wall_ns=1,
                  think=dict(tokens=0, started=False, closed=False)) for r in rows]
        self.assertEqual(grade(key, a)[1]['strict'], 240)
        for bad in (a[1:], a + a[:1]):
            with self.assertRaises(ValueError):
                grade(key, bad)


if __name__ == '__main__':
    unittest.main()
