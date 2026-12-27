"""g3_count.py on made-up cases with g3_made_up.py as the author's desk. Nothing of the test is opened, no model runs. usage: python3 test_g3_count.py"""
import contextlib
import io
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest

import g3_count
import g3_made_up
from read import sha


class Count(unittest.TestCase):
    def test_tree(self):
        rng = random.Random(1)
        cases = [g3_made_up.draw(rng) for _ in range(400)]
        for value in g3_count.VALUES:
            said = [g3_made_up.decide(c)[value] for c in cases]
            tree = g3_count.grow(cases, said)
            self.assertEqual([g3_count.decide(tree, c) for c in cases], said)  # every lesson is learned
        self.assertEqual(g3_count.grow(cases[:1]*2, ['a', 'a']), 'a')
        self.assertEqual(g3_count.grow(cases[:1]*3, ['a', 'b', 'b']), 'b')  # two answers to one case can't be split

    def test_apart(self):
        case = dict(days=10, channel='online', receipt=True, member=None, handoff='pickup', used=False, box=True, kind='tool', price=100)
        for change, far in (({}, 0), (dict(days=17), .5), (dict(price=300), 1), (dict(member=False), 1), (dict(box=False, price=None), 2)):
            self.assertEqual(g3_count.apart(case, case | change), far)

    def test_clean(self):
        good = g3_made_up.draw(random.Random(2))
        self.assertEqual(g3_count.clean(good), good)
        for bad in (None, good | dict(days='9'), good | dict(used='yes'), good | dict(price=True), good | dict(kind=['tool'])):
            self.assertIsNone(g3_count.clean(bad))

    def test_the_stand_in_agrees_with_judge2(self):
        folder = Path(g3_count.__file__).parent
        with tempfile.TemporaryDirectory() as empty:
            old, sys.argv = sys.argv, ['judge2.py', empty]
            try:
                source = (folder/'judge2.py').read_text().split("if __name__")[0]
                space = dict(__name__='judge2')
                exec(compile(source, 'judge2.py', 'exec'), space)
            except ImportError:
                self.skipTest('judge2.py needs the author\'s code')
            finally:
                sys.argv = old
        rng = random.Random(3)
        for _ in range(5000):
            case = g3_made_up.draw(rng, .06)
            self.assertEqual(space['judge'](case), g3_made_up.decide(case))

    def whole(self, spoil=0, touch=False):
        """`spoil` of the 32 readings can't be used."""
        with tempfile.TemporaryDirectory() as name:
            root, rng = Path(name), random.Random(4)
            (root/'author').mkdir()
            (root/'author/desk.py').write_text('from g3_made_up import decide, draw, read\n')
            cases = {f'desk-{i:03}': g3_made_up.draw(rng) for i in range(32)}
            (root/'key.json').write_text(json.dumps({i: g3_made_up.decide(c) for i, c in cases.items()} | {'desk-032': None}))
            (root/'MADE.sha256').write_text(f"{sha(root/'key.json')}  key.json\n{sha(root/'author/desk.py')}  author/desk.py\n")
            pins = []
            for arm, say in (('short_shown', lambda n, c: g3_made_up.decide(c) if n < 13 else {}), ('facts', lambda n, c: c if n >= spoil else 'SECRET')):
                file = root/'step-1/once'/arm/'answers.jsonl'
                file.parent.mkdir(parents=True)
                file.write_text(''.join(json.dumps(dict(id=i, answer=json.dumps(say(n, c)))) + '\n' for n, (i, c) in enumerate(cases.items())))
                pins.append(f'{sha(file)}  step-1/once/{arm}\n')
                if touch:
                    file.write_text(file.read_text() + '\n')
            (root/'hashes').write_text(''.join(pins))
            sys.modules.pop('desk', None)
            before, path, shown = (g3_count.HERE, g3_count.LIBRARIES, g3_count.BESIDE), list(sys.path), io.StringIO()
            g3_count.HERE, g3_count.LIBRARIES, g3_count.BESIDE = root, 5, {}
            try:
                with contextlib.redirect_stdout(shown):
                    out = g3_count.main(root/'author', root/'key.json', root/'step-1/once', root/'hashes')
            finally:
                (g3_count.HERE, g3_count.LIBRARIES, g3_count.BESIDE), sys.path[:] = before, path
            self.assertFalse(any(x in shown.getvalue() for x in ('desk-', 'SECRET', 'refund')))
            return out

    def test_whole(self):
        out = self.whole()
        self.assertEqual((out['right_of_32'], out['readings_used']), (dict(short_shown=13, facts=32), 32))
        self.assertEqual(out['said'].startswith('dead'), out['learned_from'][300]['program'] >= 20)
        few = self.whole(spoil=20)
        self.assertEqual((few['right_of_32']['facts'], few['readings_used'], few['said']), (12, 12, 'go on to step 1'))
        self.assertLessEqual(few['learned_from'][300]['program'], 12)
        with self.assertRaises(SystemExit):
            self.whole(touch=True)


if __name__ == '__main__':
    unittest.main()
