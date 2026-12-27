"""g1_count.py on made-up answers. The judge here is a stand-in, and nothing of the test is opened. usage: python3 test_g1_count.py"""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

import g1_count
from read import sha

DESK = 'import json\ndef read(reply):\n    try: return json.loads(reply)\n    except ValueError: return None\ndef decide(f): return {"action": f["kind"]}\n'
FACTS = dict.fromkeys(('days', 'channel', 'receipt', 'member', 'handoff', 'used', 'box', 'kind', 'price'))


class Count(unittest.TestCase):
    def run_it(self, wrong, cut=0, lengths=None, keep=True, spoil=False):
        """The first `wrong` answers of the first arm are wrong and the last `cut` of its thoughts are cut. The other arm gets one fewer right."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'author').mkdir()
            (root/'author/desk.py').write_text(DESK)
            ids = [f'desk-{i:03}' for i in range(32)]
            (root/'key.json').write_text(json.dumps({i: dict(action='a') for i in ids}))
            (root/'MADE.sha256').write_text(f"{sha(root/'key.json')}  key.json\n{sha(root/'author/desk.py')}  author/desk.py\n")
            pins = []

            def arm(run, name, say):
                out = root/'step-1'/run/name
                out.mkdir(parents=True)
                rows = [dict(id=i, answer=json.dumps(say(n)), ended=True, answer_tokens=5, prompt_tokens=100,
                             think=dict(started=True, closed=n < 32 - cut, tokens=lengths(n) if lengths else 10 + n % 7)) for n, i in enumerate(ids)]
                (out/'answers.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
                if keep:
                    (out/'private.jsonl').write_text(''.join(json.dumps(dict(id=i, text='SECRET')) + '\n' for i in ids))
                pins.append(f"{sha(out/'answers.jsonl')}  step-1/{run}/{name}\n")
            answer = lambda bad: lambda n: dict(action='b' if n < bad else 'a')
            arm('once', 'short_shown', lambda n: dict(action='b' if n % 2 else 'a'))
            arm('once', 'facts', lambda n: FACTS | dict(kind='b' if n in (0, 31) else 'a'))
            arm('thinks', 'short_shown_thinks', answer(wrong))
            arm('thinks', 'rules_shown_thinks', answer(wrong + 1))
            (root/'hashes').write_text(''.join(pins))
            if spoil:
                with (root/'step-1/thinks/short_shown_thinks/answers.jsonl').open('a') as f:
                    f.write('\n')
            sys.modules.pop('desk', None)
            before, path, g1_count.HERE = g1_count.HERE, list(sys.path), root
            shown = io.StringIO()
            try:
                with contextlib.redirect_stdout(shown):
                    out = g1_count.main(root/'author', root/'key.json', root/'step-1/once', root/'step-1/thinks', root/'hashes')
            finally:
                g1_count.HERE, sys.path[:] = before, path
            self.assertFalse(any(x in shown.getvalue() for x in ('desk-', 'SECRET', 'action')))
            return out

    def test_counts(self):
        out = self.run_it(10, cut=4)
        self.assertEqual((out['bar'], out['finished'], out['finished_wrong'], out['finished_right']), ('short_shown_thinks', 28, 10, 18))
        self.assertEqual(out['unfinished'], dict(right=4, wrong=0))
        self.assertEqual(out['differs_from_facts_and_code'], dict(wrong=9, right=0))  # message 0 is wrong in both, and 31 was cut
        self.assertEqual(out['said'], 'go on to step 1')
        self.assertEqual(out['tokens_at_least'], 28*105 + sum(10 + n % 7 for n in range(28)))

    def test_false_alarm_of_the_program(self):
        self.assertEqual(self.run_it(10)['differs_from_facts_and_code'], dict(wrong=9, right=1))

    def test_few_and_easy(self):
        self.assertEqual(self.run_it(5)['said'], 'dead: too few')
        self.assertEqual(self.run_it(27)['said'], 'dead: too few')
        self.assertEqual(self.run_it(0)['auc'], dict(length_of_thought=None, differs_from_short_shown=None))
        easy = self.run_it(10, lengths=lambda n: 100 - n)
        self.assertEqual((easy['auc']['length_of_thought'], easy['said']), (1., 'dead: an ordinary signal already finds them'))

    def test_thoughts_and_hashes(self):
        self.assertTrue(self.run_it(10)['finished_thoughts_kept'])
        lost = self.run_it(10, keep=False)
        self.assertEqual((lost['finished_thoughts_kept'], lost['said']), (False, 'stopped: the thoughts were not kept'))
        self.assertEqual(self.run_it(5, keep=False)['said'], 'dead: too few')
        with self.assertRaises(SystemExit):
            self.run_it(10, spoil=True)


if __name__ == '__main__':
    unittest.main()
