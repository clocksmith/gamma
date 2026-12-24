"""The tool table, the examples, the prompt and the rule. No model and no real answer."""
import json
from pathlib import Path
import sys
import types
import unittest

import read
import tools

HERE = Path(__file__).resolve().parent
try:
    import torch
except ImportError:
    torch = None
if torch:
    names = dict(cpu=(), passes=(), common=('check', 'clock', 'log', 'sha', 'write'), inkling=('TOKENIZER',), long=('Long',))
    real = {n: sys.modules.get(n) for n in (*names, 'think')}
    sys.modules.update({n: types.SimpleNamespace(**dict.fromkeys(x)) for n, x in names.items()})
    sys.modules['think'] = types.SimpleNamespace(THINK='<|content_thinking|>', END='<|end_message|>', MODEL='<|message_model|>', TEXT='<|content_text|>')
    import screen
    for n, module in real.items():
        sys.modules.pop(n) if module is None else sys.modules.update({n: module})


class Table(unittest.TestCase):
    def test_the_checker_reads_the_table_that_the_prompt_shows(self):
        self.assertEqual(json.loads((HERE/'tools.json').read_text()), tools.table())
        self.assertEqual(len(tools.TOOLS), 27)
        for name, _, args in tools.TOOLS:
            self.assertIn('\n' + name + ': ', '\n' + tools.listing())
            self.assertIn('\n' + name + '(' + ', '.join(a[0] for a in args)[:4], '\n' + tools.short())
            self.assertEqual(len({k for a in args for k in (a[0], *a[4])}), sum(1 + len(a[4]) for a in args), name)

    def test_the_examples_use_real_tools_and_arguments(self):
        table = tools.table()['tools']
        for _, _, calls in tools.EXAMPLES:
            for name, args in calls:
                self.assertLessEqual(set(args), set(table[name]))
                self.assertTrue(all(k in args for k, spec in table[name].items() if spec['required']))


class Rule(unittest.TestCase):
    def says(self, thought=9999, **right):
        return read.verdict(dict(dict.fromkeys(read.ARMS, 0), **right), thought).split(':')[0]

    def test_each_row_of_the_table(self):
        self.assertEqual(self.says(short=43, think=45), 'stop')
        self.assertEqual(self.says(short=43, think=46), 'there is room')
        self.assertEqual(self.says(short3=42, think=42), 'there is room')
        self.assertEqual(self.says(full3=35, think=35), 'look at the questions first')
        self.assertEqual(self.says(three=48), 'stop')
        self.assertEqual(self.says(short3=30, think=43, thought=1440), 'stop')
        self.assertEqual(self.says(short3=30, think=43, thought=1441), 'there is room')
        self.assertEqual(self.says(short3=30, think=42, thought=100), 'there is room')
        self.assertEqual(self.says(bare=48, short=40), 'stop')


@unittest.skipUnless(torch, 'needs torch')
class Prompt(unittest.TestCase):
    def test_what_each_arm_is_shown(self):
        for arm, (listed, solved, thinks) in screen.ARMS.items():
            text = screen.opening(arm)
            self.assertEqual((tools.short() in text, tools.listing() in text), (listed == 'short', listed == 'full'), arm)
            self.assertEqual((tools.EXAMPLES[0][0] in text, 'level: 0.2' in text, tools.EXAMPLES[0][1] in text), (solved, thinks, thinks), arm)
            self.assertGreater(text.index(tools.FORM), text.find('The tools:'))
            self.assertTrue(text.endswith('<|message_user|><|content_text|>'))
            self.assertEqual(screen.closing(arm).endswith('<|content_text|>'), not thinks)

    def test_every_arm_goes_first_once_in_six_batches(self):
        self.assertEqual({screen.rotation(n)[0] for n in range(6)}, set(screen.ARMS))
        self.assertTrue(all(sorted(screen.rotation(n)) == sorted(screen.ARMS) for n in range(6)))


if __name__ == '__main__':
    unittest.main()
