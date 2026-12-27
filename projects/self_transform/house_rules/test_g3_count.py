"""g3_count.py on made-up cases with g3_made_up.py as the author's desk. Nothing of the test is opened, no model runs. usage: python3 test_g3_count.py"""
import contextlib
import io
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest

import build
import g3_count
import g3_made_up
import lessons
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

    def whole(self, spoil=0, touch=False, word='made up', change=lambda c: c, teach=None):
        """`spoil` of the 32 readings can't be used, and `change` misreads the others. The requests and lessons come from build.py and lessons.py themselves. Returns the output, the test's true cases and the lessons used."""
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root/'author').mkdir()
            (root/'author/desk.py').write_text('from g3_made_up import decide, draw, read, write\n')
            (root/'seed').write_text('made up\n')
            sys.modules.pop('desk', None)
            before, path, shown, used = (g3_count.HERE, g3_count.LIBRARIES, g3_count.BESIDE, g3_count.learned), list(sys.path), io.StringIO(), []
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    build.main(root/'author', root/'seed', root/'made')
                    lessons.main(root/'author', root/'seed', root/'made', root/'data', 1200, 32)
                if teach:
                    (root/'data/train.jsonl').write_text(teach((root/'data/train.jsonl').read_text()))
                rows = [json.loads(x) for n in (1, 2, 3) for x in (root/f'made/step-{n}/requests.jsonl').read_text().splitlines()]
                true = [json.loads(r['messages'][0]['content'].split(build.MARK)[1].removesuffix(build.END).split(' ', 2)[2]) for r in rows]
                files = {'key.json': root/'made/key.json', 'author/desk.py': root/'author/desk.py', 'lora-train/data/train.jsonl': root/'data/train.jsonl'} | {f'step-{n}/requests.jsonl': root/f'made/step-{n}/requests.jsonl' for n in (1, 2, 3)}
                (root/'MADE.sha256').write_text(''.join(f'{sha(f)}  {n}\n' for n, f in files.items()))
                pins = []
                for arm, say in (('short_shown', lambda n, c: g3_made_up.decide(c) if n < 13 else {}), ('facts', lambda n, c: 'SECRET' if n < spoil else change(c))):
                    file = root/'step-1/once'/arm/'answers.jsonl'
                    file.parent.mkdir(parents=True)
                    file.write_text(''.join(json.dumps(dict(id=f'desk-{n:03}', answer=json.dumps(say(n, c)))) + '\n' for n, c in enumerate(true[:32])))
                    pins.append(f'{sha(file)}  step-1/once/{arm}\n')
                    if touch:
                        file.write_text(file.read_text() + '\n')
                (root/'hashes').write_text(''.join(pins))
                (root/'seed').write_text(word)
                g3_count.HERE, g3_count.LIBRARIES, g3_count.BESIDE = root, 5, {}
                g3_count.learned = lambda *a: used.append(a[0]) or before[3](*a)
                with contextlib.redirect_stdout(shown):
                    out = g3_count.main(root/'author', root/'seed', root/'made', root/'data', root/'step-1/once', root/'hashes')
            finally:
                (g3_count.HERE, g3_count.LIBRARIES, g3_count.BESIDE, g3_count.learned), sys.path[:] = before, path
            self.assertFalse(any(x in shown.getvalue() for x in ('desk-', 'SECRET', 'refund', 'made up')))
            return out, true, used[0]

    def test_no_lesson_is_a_test_case(self):
        """1B's two faults: a right reading with its keys in another order, and a misread price. With missing readings too, the lessons stay the same 1,200 and no test case is among them."""
        nine = lambda c: tuple(c[k] for k in g3_count.KEYS)
        plain = self.whole()[2]
        for how in (dict(change=lambda c: dict(reversed(c.items()))), dict(change=lambda c: c | dict(price=1)), dict(spoil=20)):
            _, true, (cases, answers) = self.whole(**how)
            self.assertEqual((cases, answers), plain)
            self.assertEqual((len(true), len({nine(c) for c in cases})), (128, 1200))
            self.assertFalse({nine(c) for c in true} & {nine(c) for c in cases})
            self.assertEqual(answers, [g3_made_up.decide(c) for c in cases])

    def test_a_library_repeats_no_lesson(self):
        taught, grown, grow = ([dict(g3_made_up.draw(random.Random(n)), price=n) for n in range(1, 401)], ['x']*400), [], g3_count.grow
        g3_count.grow = lambda cases, answers: grown.append(cases) or grow(cases, answers)
        try:
            g3_count.learned((taught[0], [dict.fromkeys(g3_count.VALUES, 'x')]*400), 300, 2, {0: None}, {})
        finally:
            g3_count.grow = grow
        self.assertEqual([len({c['price'] for c in cases}) for cases in grown], [300]*6)
        self.assertNotEqual(grown[0], grown[3])

    def test_whole(self):
        out = self.whole()[0]
        self.assertEqual((out['right_of_32'], out['readings_used']), (dict(short_shown=13, facts=32), 32))
        self.assertEqual(out['said'].startswith('stop'), out['learned_from'][300]['program'] >= 20)
        few = self.whole(spoil=20)[0]
        self.assertEqual((few['right_of_32']['facts'], few['readings_used'], few['said']), (12, 12, 'go on to step 1'))
        self.assertLessEqual(few['learned_from'][300]['program'], 12)
        late = self.whole(change=lambda c: c | dict(days=99))[0]
        self.assertLess(late['learned_from'][300]['program'], out['learned_from'][300]['program'])  # the trees decide from the readings
        for bad in (dict(touch=True), dict(word='another word'), dict(teach=lambda text: text.split('\n', 1)[1])):
            with self.assertRaises(SystemExit):
                self.whole(**bad)


if __name__ == '__main__':
    unittest.main()
