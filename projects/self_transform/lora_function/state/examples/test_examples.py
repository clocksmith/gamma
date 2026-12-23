"""The solved questions, and read.py's choice and verdict. Runs are made up; no answer or key of the 120 is read."""
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


sys.path.insert(0, str(HERE.parent/'fresh'))
fixture = load('fresh_fixture', HERE.parent/'fresh'/'test_read.py')
examples, reader = load('examples', HERE/'examples.py'), load('examples_read', HERE/'read.py')
IDS, STOCK, FILE = fixture.IDS, reader.STOCK, reader.FILE
OPEN = reader.state.rows(HERE.parent/'evidence'/'stage2'/STOCK/'answers.jsonl')


class Turns(unittest.TestCase):
    def test_every_thought_ends_on_the_right_answer(self):
        for r in examples.solved():
            for style in (examples.every_step, examples.only_what_counts):
                self.assertEqual(style(r['program'], r['query']).splitlines()[-1].split('. ')[-1], f"{r['query']} {r['expected']}")

    def test_the_slice_holds_each_count_the_answer_passes_through(self):
        r = examples.solved()[0]
        self.assertEqual(examples.only_what_counts(r['program'], r['query']),
                         'Steps that matter for elm: 3, 5, 8, 12\nflint 24\n3. flint 19\n5. elm 19\n8. elm 25\n12. elm 30')

    def test_a_swap_moves_both_bins_and_an_empty_copy_says_so(self):
        text = examples.every_step(dict(start=dict(a=1, b=2), operations=[dict(kind='swap', bins=['a', 'b']), dict(kind='add', bins=['a'], amount=3),
                                                                         dict(kind='copy', bins=['a', 'b']), dict(kind='copy', bins=['b', 'a'])]), 'b')
        self.assertEqual(text, 'a 1, b 2\n1. a 2, b 1\n2. a 5\n3. a 1\n4. no change\nb 1')

    def test_the_turns_are_the_template_s(self):
        """As the model's chat template renders them: the thought, the answer, the end of the model's turn, the user's next turn."""
        r = examples.solved()[0]
        q, t = r['messages'][1]['content'], examples.every_step(r['program'], r['query'])
        self.assertTrue(examples.before('steps').startswith(
            f'{q}<|end_message|><|message_model|><|content_thinking|>{t}<|end_message|><|message_model|><|content_text|>30<|end_message|>'
            '<|content_model_end_sampling|><|message_user|><|content_text|>Initially'))
        self.assertTrue(examples.before('answers').startswith(f'{q}<|end_message|><|message_model|><|content_text|>30<|end_message|>'))
        self.assertTrue(all(examples.before(s).endswith('<|message_user|><|content_text|>') for s in examples.STYLES))

    def test_the_question_comes_last_and_an_example_is_never_asked(self):
        row = dict(id='x', set='s', depth=1, messages=[dict(role='system', content='S'), dict(role='user', content='Q?')])
        asked, = examples.ask([row], 'slice')
        self.assertEqual(asked['messages'], [row['messages'][0], dict(role='user', content=examples.before('slice') + 'Q?')])
        self.assertEqual({k: asked[k] for k in ('id', 'set', 'depth')}, dict(id='x', set='s', depth=1))
        row['messages'][1]['content'] = examples.solved()[1]['messages'][1]['content']
        with self.assertRaisesRegex(ValueError, 'one of the questions'):
            examples.ask([row], 'slice')


class Read(unittest.TestCase):
    setUp, arm = fixture.Read.setUp, fixture.Read.arm

    def run_of(self, style, folder, rows, dev=False, **more):
        out = Path(folder)/STOCK
        out.mkdir(parents=True)
        (out/'answers.jsonl').write_text(''.join(json.dumps(r | dict(prompt_tokens=1300)) + '\n' for r in rows))
        n = len(rows)
        (out/'batches.jsonl').write_text(json.dumps(dict(prefill_ns=10**9, decode_ns=10**9)) + '\n')
        (out/'receipt.json').write_text(json.dumps({**reader.fresh.ENGINE, 'prompts': 'e', 'worker': reader.PINS['bins.py'], 'orders': [[STOCK]] * -(-n // 12),
            'parity': reader.fresh.LOCKED['parity'], 'data': reader.PINS[('dev-' if dev else '') + style + '.jsonl'], 'arm': STOCK, 'adapter': None, 'adapter_in': None,
            'level': '0.1', 'added': '', 'weights_moved': None, 'switch_ns': 0, 'serve_ns': 1, 'count': n, 'window': 1152 + reader.ADDED[style],
            'answers': fixture.digest(out/'answers.jsonl')} | more))

    def dev(self, long=None, **styles):
        """styles: name=(steps a question, questions made wrong)."""
        root = self.root/'dev'
        root.mkdir()
        first = list(OPEN)[:reader.FIRST]
        key = self.root/'open.json'
        key.write_text(json.dumps({i: dict(expected=OPEN[i]['answer'], depth=1, set=0) for i in OPEN}))
        for name, (steps, wrong) in (dict(answers=(500, 0), steps=(500, 0), slice=(500, 0)) | styles).items():
            self.run_of(name, root/('dev-' + name), [OPEN[i] | dict(steps=steps) | (dict(answer='x') if n < wrong else {}) for n, i in enumerate(first)], dev=True)
        pins = reader.PINS
        (root/'long').write_text(json.dumps(dict(data=[pins['dev-steps.jsonl'], pins['dev-answers.jsonl']], worker=pins['long_check.py'], decoder=pins['generate.py'],
                                                 long=pins['long.py'], model=reader.fresh.ENGINE['model'], positions=41, same_tokens=True, holds=True, gap=1e-3) | (long or {})))
        self.enterContext(patch.object(reader, 'OPEN_KEY', fixture.digest(key)))
        return key, root

    def test_the_cheapest_close_style_is_chosen(self):
        self.assertEqual(reader.choose(*self.dev(answers=(10, 2), steps=(150, 1), slice=(160, 0)))['chosen'], 'steps')

    def test_if_none_is_close_the_most_right_is_chosen(self):
        self.assertEqual(reader.choose(*self.dev(answers=(10, 9), steps=(150, 3), slice=(100, 4)))['chosen'], 'steps')

    def test_a_long_prompt_fault_stops_the_choice(self):
        for n, bad in enumerate((dict(gap=.1), dict(same_tokens=False), dict(holds=False), dict(data=['x', 'y']), dict(positions=1))):
            with self.subTest(bad):
                key, root = self.dev(long=bad)
                with self.assertRaisesRegex(ValueError, 'long prompts'):
                    reader.choose(key, root)
                root.rename(self.root/f'old{n}')

    def final(self, steps, wrong=(), style='steps', file_wrong=(), published=None, **more):
        key, dev = self.dev(steps=(150, 0))
        base = fixture.read
        arms = {base.STOCK: self.arm('screen', base.STOCK, 400), base.STATE: self.arm('screen', base.STATE, 200, adapter=base.TEACHER_SHA),
                FILE: self.arm('screen', FILE, 210, file_wrong, adapter=base.FILE_SHA, weights_moved=base.MOVED)}
        sealed = self.root/'screen'/'screen.json'
        sealed.write_text(json.dumps(dict(status='sealed', reason=None, skipped=dict.fromkeys(arms, 0), count=120, max_losses=3, arms=arms)))
        rows = [dict(id=i, answer='x' if i in wrong else fixture.KEY[i]['expected'], ended=True, steps=steps + fixture.KEY[i]['depth'],
                     think=dict(started=True, closed=True, tokens=steps)) for i in IDS]
        self.run_of(style, self.root/'final', rows, **more)
        return reader.read(self.key, self.root/'screen', fixture.digest(sealed), key, dev, style, self.root/'final',
                           published or reader.lock(style, self.root/'final'), self.draw)

    def test_dearer_examples_do_not_give_the_skill(self):
        out = self.final(300)
        self.assertEqual((out['verdict'], out['examples_already_give_the_skill']), ('beats', False))
        self.assertEqual((out['prompt_tokens'], out['gap_to_teacher']['steps']), (120 * 1300, 12000))

    def test_equal_or_cheaper_examples_do(self):
        self.assertTrue(self.final(210)['examples_already_give_the_skill'])

    def test_cheaper_examples_do(self):
        self.assertEqual(self.final(120, IDS[:3])['verdict'], 'loses to')

    def test_cheap_examples_that_lose_answers_do_not(self):
        self.assertFalse(self.final(120, IDS[:4])['examples_already_give_the_skill'])

    def test_only_the_chosen_style_is_read(self):
        with self.assertRaisesRegex(ValueError, 'chosen on open questions is steps'):
            self.final(300, style='slice')

    def test_a_run_that_is_not_the_published_one_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'published'):
            self.final(300, published='x')

    def test_a_file_that_did_not_qualify_is_not_compared(self):
        with self.assertRaisesRegex(ValueError, 'did not qualify'):
            self.final(300, file_wrong=IDS[:1])

    def test_runs_that_are_not_the_plans_are_refused(self):
        rows = [OPEN[i] for i in OPEN]
        for n, bad in enumerate((dict(window=1152), dict(data='x'), dict(adapter='x'), dict(adapter_in='file'), dict(weights_moved=dict(moved=1)), dict(worker='x'),
                                 dict(level='0.2'), dict(parity=reader.fresh.LOCKED['parity'] | dict(cached=9e-5)), dict(answers='x'), dict(count=119), dict(orders=[]))):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.run_of('steps', self.root/f'bad{n}', rows, **bad)
                reader.lock('steps', self.root/f'bad{n}')


class Pins(unittest.TestCase):
    def test_the_runs_use_stage_1_s_inputs(self):
        ours = {'long_check.py', *(d + s + '.jsonl' for d in ('', 'dev-') for s in reader.ADDED)}
        self.assertEqual({n for n, d in reader.PINS.items() if reader.fresh.PINS.get(n) != d}, ours)
        self.assertEqual(reader.PINS['long_check.py'], reader.digest(HERE/'long_check.py'))

    def test_the_launcher_gives_each_style_the_same_room(self):
        text = (HERE/'examples.sh').read_text()
        for style, added in reader.ADDED.items():
            self.assertIn(f'  {style}) window={1152 + added} ;;', text)


if __name__ == '__main__':
    unittest.main()
