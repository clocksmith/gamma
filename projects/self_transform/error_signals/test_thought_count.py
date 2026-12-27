"""thought_count.py on made-up databases, prompts, keys and answers. No answer of the test is opened. usage: python3 test_thought_count.py"""
import contextlib
from fractions import Fraction as F
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import types
import unittest

import ground_count as g
import test_ground_count as made
import thought_count as t


class Letters:
    """A tokenizer whose tokens are single characters."""
    from_file = classmethod(lambda cls, path: cls())

    def encode(self, words, add_special_tokens):
        return types.SimpleNamespace(ids=[ord(c) for c in words], offsets=[(n, n + 1) for n in range(len(words))])


HEAD = '<|message_system|><|content_text|>s<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|><|content_text|>'
TAIL = '<|end_message|><|message_model|>'


def ask(i, tables):
    return dict(id=i, messages=[dict(role='system', content='s'), dict(role='user', content='T'*tables + t.RULES + ' x' + '\n\nQuestion: q')])


def sha_of(row):
    return sha256(str([ord(c) for c in HEAD + row['messages'][1]['content'] + TAIL]).encode()).hexdigest()


class Step0(unittest.TestCase):
    def test_weights(self):
        self.assertEqual(t.weights([3, 2, 2, 2, 1], 2), [1, F(1, 3), F(1, 3), F(1, 3), 0])
        self.assertEqual(t.weights([(True, 1), (False, 9), (True, 2)], 1), [0, 0, 1])
        for score, wrong, n in (([3, 2, 2, 2, 1], [1, 1, 0, 0, 1], 2), ([5]*4, [1, 0, 0, 1], 2), ([4, 3, 2, 1], [0, 1, 1, 0], 3)):
            w = t.weights(score, n)
            self.assertEqual((sum(w), sum(x for x, y in zip(w, wrong) if y)), (n, g.caught(score, wrong, n)))

    def test_leads(self):
        """Two more wrong ones, both in database a. In b the lists catch the same."""
        wrong, base = [1, 1, 1, 0, 0], ['a', 'a', 'b', 'b', 'a']
        self.assertEqual(t.leads([1, 1, 1, 0, 0], [0, 0, 1, 1, 1], wrong, base), (2, 0))
        self.assertEqual(t.leads([1, 1, 1, 0, 0], [0, 1, 0, 1, 1], wrong, base), (2, 1))
        self.assertEqual(t.leads([1, 1, 0, 0, 0], [0, 0, 1, 0, 1], wrong, base), (1, -1))  # behind outside a
        self.assertEqual(t.leads([F(1, 2)]*5, [0, 0, 0, 1, 1], wrong, base), (F(3, 2), F(1, 2)))

    def test_the_rules(self):
        """9 wrong of 62, 15 reviews, as in the first count. A cheap rival that lists k of the wrong ones first."""
        wrong = [True]*9 + [False]*53

        def rival(hits):
            return [2 if n in hits else 0 if n < 9 else 1 for n in range(62)]
        spread = [0, 0, 0, 0, 1, 2, 3, 4, 5] + [n % 8 for n in range(53)]
        said = lambda hits, base=spread: t.judge(dict(weak=[0]*9 + [1]*53, one=rival(hits)), wrong, base)
        out = said(range(4, 9))  # the rival has all five outside the big database
        self.assertEqual((out['rivals']['one'], out['said']), (dict(caught=5., a_perfect_list_leads_by=4., and_without_one_database_by_at_least=0.), 'closed: even a perfect list leads in one database only'))
        out = said((0, 4, 5, 6, 7))
        self.assertEqual((out['rivals']['one']['and_without_one_database_by_at_least'], out['said']), (1., 'open: a perfect list could pass'))
        self.assertEqual(said(range(7), [n % 8 for n in range(62)])['said'], 'open: a perfect list could pass')  # 7 is allowed, and 2 are left in two databases
        self.assertEqual(said(range(8))['said'], 'closed: a cheap rival leaves too little')
        self.assertEqual((out['eligible'], out['wrong'], out['reviews']), (62, 9, 15))
        tied = t.judge(dict(tied=[1]*7 + [0]*2 + [1]*7 + [2]*2 + [0]*44), wrong, spread)['rivals']['tied']  # 13 places for 14 tied ones
        self.assertEqual(tied['caught'], 6.5)
        with self.assertRaises(SystemExit):
            t.judge(dict(x=[0]*20), [True]*6 + [False]*14, [0]*20)

    def test_tables_out_of_view(self):
        row = ask('i', 100)
        size, start = len(HEAD + row['messages'][1]['content'] + TAIL), len(HEAD)
        said = lambda thought: dict(prompt_sha=sha_of(row), think=dict(tokens=thought))
        for gone in (0, 1, 40, 100):
            self.assertEqual(t.outside(row, said(start + gone + 1024 - size - 4), Letters()), F(gone, 100))
        self.assertEqual(t.outside(row, said(0), Letters()), 0)
        self.assertEqual(t.outside(row, said(5000), Letters()), 1)
        with self.assertRaises(SystemExit):
            t.outside(ask('i', 101), said(0), Letters())

    def test_rivals(self):
        rows = [dict(id=i, think=dict(tokens=n), answer_tokens=9 - n, prompt_sha=sha_of(ask(i, 5))) for n, i in enumerate('abc')]
        both = dict(a=dict(rows=[(1, 2), (1, 2)], sql='SELECT a, b FROM t WHERE a > 1'), b=dict(rows=[(None,)], sql='SELECT a FROM t'), c=dict(rows=[(1,), (2,)], sql='SELECT a FROM t'))
        fast = dict(a=both['a'], b=dict(rows=None, sql=''), c=dict(rows=[(2,), (1,)], sql=''))
        got = t.rivals(rows, both, fast, {i: ask(i, 5) for i in 'abc'}, Letters())
        self.assertEqual(list(got.values()), [[0, 1, 2], [False, True, False], [(False, 0), (True, 1), (False, 2)], [9, 8, 7], [3, 1, 1], [2, 1, 1], [True, True, False], [0, 0, 0]])

    def test_the_parts_are_signals_own(self):
        text = (Path(__file__).with_name('signals.py')).read_text()
        self.assertIn('SHAPE = ' + text.split('SHAPE = ')[1].split('\n')[0], Path(t.__file__).read_text())

    def whole(self, kinds, fast, change=lambda root: None, command=False):
        """main() behind ground_count's own made-up folders, with prompts whose hashes are the answers'."""
        def run(*paths):
            root = paths[0].parent
            asked = [ask(f'hidden-{n}', 50) for n in range(len(kinds))]
            (root/'both.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in asked))
            (root/'sql/PINS2.sha256').write_text(g.sha(root/'both.jsonl') + '  both.jsonl\n')
            file = root/'both/answers.jsonl'
            rows = [r | dict(prompt_sha=sha_of(a)) for r, a in zip(g.grade.lines(file), asked)]
            file.write_text(''.join(json.dumps(r) + '\n' for r in rows))
            pins = root/'sql/ANSWERS2.sha256'
            pins.write_text(''.join(f"{g.sha(root/a/'answers.jsonl')}  quick-sql2/{a}/answers.jsonl\n" for a in ('both', 'fast')))
            change(root)
            return (t.command if command else t.main)(*([[*map(str, paths), str(root/'both.jsonl'), 'tok']] if command else [*paths, root/'both.jsonl', root/'tok']))
        before = sys.modules.get('tokenizers')
        sys.modules['tokenizers'] = types.SimpleNamespace(Tokenizer=Letters)
        try:
            return made.Count.run_it(self, kinds, fast, base=lambda n: f'base-{n % 8}', run=run)
        finally:
            sys.modules.pop('tokenizers')
            if before:
                sys.modules['tokenizers'] = before

    def test_whole(self):
        kinds = ['wrong']*9 + ['right']*55
        out = self.whole(kinds, kinds)
        self.assertEqual((out['eligible'], out['wrong'], out['reviews'], out['said']), (64, 9, 16, 'open: a perfect list could pass'))
        self.assertEqual(out['rivals']["rows differ from fast's"]['caught'], 2.25)
        form = ['form']*9 + ['right']*55  # an extra column in every wrong one
        self.assertEqual(self.whole(form, form)['said'], 'closed: a cheap rival leaves too little')

    def test_refusals(self):
        kinds = ['wrong']*9 + ['right']*55
        with self.assertRaisesRegex(SystemExit, 'other requests'):
            self.whole(kinds, kinds, lambda root: (root/'both.jsonl').write_text('{}'))
        with self.assertRaisesRegex(SystemExit, 'does not say ground'):
            self.whole(['wrong']*3 + ['right']*61, None)
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as stop:
            self.whole(kinds, kinds, lambda root: (root/'data/base-0/base-0.sqlite').write_bytes(b''), command=True)
        self.assertTrue(str(stop.exception).startswith('stopped by an unexpected error') and not errors.getvalue())


if __name__ == '__main__':
    unittest.main()
