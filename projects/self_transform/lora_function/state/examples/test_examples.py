"""The solved questions, and read.py's choice and verdict. Runs are made up; no answer or key of the 120 is read."""
import importlib.util
import json
from pathlib import Path
import shutil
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
IDS, STOCK, FILE, base = fixture.IDS, reader.STOCK, reader.FILE, fixture.read
OPEN = reader.state.rows(HERE.parent/'evidence'/'stage2'/STOCK/'answers.jsonl')
FIRST = list(OPEN)[:36]
LONG = dict(prompt_tokens=[1690, 1370], data=[reader.PINS['dev-taught.jsonl'], reader.PINS['dev-steps.jsonl']], worker=reader.PINS['long_check.py'],
            decoder=reader.PINS['generate.py'], long=reader.PINS['long.py'], model=reader.fresh.ENGINE['model'], positions=41, same_tokens=True, holds=True, gap=1e-3)


class Turns(unittest.TestCase):
    def test_every_thought_ends_on_the_right_answer(self):
        for r in (*examples.solved(), *examples.generate('train', 40, 0)):
            for show in (examples.every_step, examples.only_what_counts):
                self.assertEqual(show(r['program'], r['query']).splitlines()[-1].split('. ')[-1], f"{r['query']} {r['expected']}")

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
        front = {s: examples.before(examples.shown(s)) for s in examples.STYLES}
        self.assertTrue(front['steps'].startswith(
            f'{q}<|end_message|><|message_model|><|content_thinking|>{t}<|end_message|><|message_model|><|content_text|>30<|end_message|>'
            '<|content_model_end_sampling|><|message_user|><|content_text|>Initially'))
        self.assertTrue(front['answers'].startswith(f'{q}<|end_message|><|message_model|><|content_text|>30<|end_message|>'))
        self.assertEqual(front['one'].count('<|message_model|>'), 2)
        self.assertTrue(front['steps'].endswith(front['one']) and all(f.endswith('<|message_user|><|content_text|>') for f in front.values()))

    def saved(self, **more):
        return ([dict(id=i, messages=['', dict(content='Q' + i)]) for i in examples.TAUGHT], [dict(id=i, answer='7', ended=True, think=dict(closed=True)) | more for i in examples.TAUGHT],
                [dict(id=i, text='T' + i) for i in examples.TAUGHT])

    def test_the_teacher_s_thoughts_are_shown_whole_and_past_the_questions_that_choose(self):
        self.assertEqual(examples.shown('taught', self.saved()), [('Q' + i, 'T' + i, '7') for i in examples.TAUGHT])
        self.assertTrue(all(i in OPEN and i not in FIRST for i in examples.TAUGHT))
        with self.assertRaisesRegex(ValueError, 'cut off'):
            examples.shown('taught', self.saved(ended=False))

    def test_the_question_comes_last_and_an_example_is_never_asked(self):
        row, shown = dict(id='x', set='s', depth=1, messages=[dict(role='system', content='S'), dict(role='user', content='Q?')]), examples.shown('slice')
        asked, = examples.ask([row], shown)
        self.assertEqual(asked['messages'], [row['messages'][0], dict(role='user', content=examples.before(shown) + 'Q?')])
        self.assertEqual({k: asked[k] for k in ('id', 'set', 'depth')}, dict(id='x', set='s', depth=1))
        row['messages'][1]['content'] = shown[1][0]
        with self.assertRaisesRegex(ValueError, 'one of the questions'):
            examples.ask([row], shown)


class Pick(unittest.TestCase):
    def test_every_style_that_could_match_the_file_is_kept(self):
        """Choosing only the cheapest would hide a second style that does give the skill."""
        table = dict(a=dict(right=34, steps=150), b=dict(right=36, steps=160), c=dict(right=36, steps=231), d=dict(right=33, steps=10), e=dict(right=36, steps=220))
        self.assertEqual(reader.pick(table, 36, 200), ['a', 'b', 'e'])

    def test_if_none_could_the_nearest_is_kept(self):
        self.assertEqual(reader.pick(dict(a=dict(right=36, steps=400), b=dict(right=35, steps=300), c=dict(right=36, steps=300), d=dict(right=20, steps=9)), 36, 200), ['c'])
        self.assertEqual(reader.pick(dict(a=dict(right=20, steps=9), b=dict(right=30, steps=900), c=dict(right=30, steps=800)), 36, 200), ['c'])


class Read(unittest.TestCase):
    setUp = fixture.Read.setUp

    def arm(self, name, steps, wrong=(), **more):
        """A made-up arm of the fresh test's stage 1, with the prompt lengths that a real one has."""
        fixture.Read.arm(self, 'screen', name, steps, wrong, **more)
        out = self.root/'screen'/name
        rows = [json.loads(x) | dict(prompt_tokens=280) for x in (out/'answers.jsonl').read_text().splitlines()]
        (out/'answers.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
        self.alter(out/'receipt.json', answers=fixture.digest(out/'answers.jsonl'))
        return fixture.digest(out/'receipt.json')

    def alter(self, path, **new):
        first, *rest = path.read_text().splitlines(keepends=True)
        path.write_text(json.dumps(json.loads(first) | new) + '\n' + ''.join(rest))

    def write(self, name, rows, **more):
        """What bins.py would leave for one style. `name` has dev- in front for the open questions."""
        style, n, out = name.removeprefix('dev-'), len(rows), self.root/'runs'/f'examples-{name}'/STOCK
        out.mkdir(parents=True)
        (out/'answers.jsonl').write_text(''.join(json.dumps(r | dict(prompt_tokens=r['prompt_tokens'] + reader.ADDED[style])) + '\n' for r in rows))
        (out/'batches.jsonl').write_text(''.join(json.dumps(dict(requests=len(rows[k:k + 12]), steps=sum(r['steps'] for r in rows[k:k + 12]), prefill_ns=10**9, decode_ns=10**9)) + '\n'
                                                 for k in range(0, n, 12)))
        (out/'receipt.json').write_text(json.dumps({**reader.fresh.ENGINE, 'prompts': style, 'worker': reader.PINS['bins.py'], 'orders': [[STOCK]] * -(-n // 12),
            'parity': reader.fresh.LOCKED['parity'], 'data': reader.PINS[name + '.jsonl'], 'arm': STOCK, 'adapter': None, 'adapter_in': None,
            'level': '0.1', 'added': '', 'weights_moved': None, 'switch_ns': 0, 'serve_ns': 1, 'count': n, 'window': 1152 + reader.ADDED[style],
            'answers': fixture.digest(out/'answers.jsonl')} | more))

    def dev(self, long=None, **styles):
        """styles: name=(steps a question, questions made wrong). The locked file took about 250 steps a question on these."""
        key = self.root/'open.json'
        key.write_text(json.dumps({i: dict(expected=OPEN[i]['answer'], depth=1, set=0) for i in OPEN}))
        for name, (steps, wrong) in (dict.fromkeys(reader.ADDED, (500, 0)) | styles).items():
            self.write('dev-' + name, [OPEN[i] | dict(steps=steps) | (dict(answer='x') if n < wrong else {}) for n, i in enumerate(FIRST)])
        (self.root/'runs'/'examples-long').write_text(json.dumps(LONG | (long or {})))
        self.enterContext(patch.object(reader, 'OPEN_KEY', fixture.digest(key)))
        return key, self.root/'runs'

    def test_the_styles_are_chosen_on_open_answers(self):
        out = reader.choose(*self.dev(answers=(10, 3), steps=(150, 2), slice=(270, 0), taught=(290, 0)))
        self.assertEqual(out['chosen'], ['steps', 'slice'])
        self.assertEqual((out['stock']['steps'], out['file']['steps']), (15787, 9019))

    def test_styles_asked_the_same_prompts_are_refused(self):
        key, runs = self.dev()
        self.alter(runs/'examples-dev-one'/STOCK/'receipt.json', prompts='steps')
        with self.assertRaisesRegex(ValueError, 'same prompts'):
            reader.choose(key, runs)

    def test_a_long_prompt_fault_stops_the_choice(self):
        for bad in (dict(gap=.1), dict(gap=-5.), dict(gap=False), dict(same_tokens=False), dict(same_tokens=1), dict(holds=False), dict(holds=1),
                    dict(data=['x', 'y']), dict(positions=1), dict(prompt_tokens=[1690, 1015])):
            with self.subTest(bad):
                key, runs = self.dev(long=bad)
                with self.assertRaisesRegex(ValueError, 'long prompts'):
                    reader.choose(key, runs)
                shutil.rmtree(runs)

    def final(self, file_wrong=(), spoil=None, more=None, **styles):
        """styles: name=(steps a question, wrong ids) on the 120, for the styles that the open answers choose: steps and slice."""
        key, runs = self.dev(steps=(150, 1), slice=(160, 0))
        arms = {base.STOCK: self.arm(base.STOCK, 400), base.STATE: self.arm(base.STATE, 200, adapter=base.TEACHER_SHA),
                FILE: self.arm(FILE, 210, file_wrong, adapter=base.FILE_SHA, weights_moved=base.MOVED)}
        sealed = self.root/'screen'/'screen.json'
        sealed.write_text(json.dumps(dict(status='sealed', reason=None, skipped=dict.fromkeys(arms, 0), count=120, max_losses=3, arms=arms)))
        for name, (steps, wrong) in (dict(steps=(300, ()), slice=(300, ())) | styles).items():
            self.write(name, [dict(id=i, answer='x' if i in wrong else fixture.KEY[i]['expected'], ended=True, steps=steps + fixture.KEY[i]['depth'], prompt_tokens=280,
                                   think=dict(started=True, closed=True, tokens=steps)) for i in IDS], **(more or {}))
        choice = reader.choose(key, runs)
        locks = choice['dev_digest'], reader.lock(choice['chosen'], runs)
        if spoil:
            spoil(runs)
        return reader.read(self.key, self.root/'screen', fixture.digest(sealed), key, runs, *locks, self.draw)

    def test_dearer_examples_do_not_give_the_skill(self):
        out = self.final()
        self.assertEqual(({s: r['verdict'] for s, r in out['styles'].items()}, out['examples_already_give_the_skill']), (dict(steps='beats', slice='beats'), False))
        self.assertEqual((out['styles']['steps']['prompt_tokens'], out['styles']['steps']['prefill_s'], out['styles']['steps']['gap_to_teacher']['steps']), (120 * 1373, 10, 12000))

    def test_one_style_that_matches_the_file_is_enough(self):
        """The cheapest style loses four answers here. The other one gives the skill, and it must count."""
        out = self.final(steps=(120, IDS[:4]), slice=(210, ()))
        self.assertEqual({s: r['verdict'] for s, r in out['styles'].items()}, dict(steps='beats', slice='ties with'))
        self.assertTrue(out['examples_already_give_the_skill'])

    def test_cheaper_examples_three_behind_give_it(self):
        self.assertEqual(self.final(steps=(120, IDS[:3]))['styles']['steps']['verdict'], 'loses to')

    def test_a_chosen_style_that_was_not_run_is_missed(self):
        with self.assertRaises(FileNotFoundError):
            self.final(spoil=lambda runs: shutil.rmtree(runs/'examples-slice'))

    def test_runs_changed_after_they_were_published_are_refused(self):
        def dearer(runs):  # so that slice would no longer be chosen
            out = runs/'examples-dev-slice'/STOCK
            for n, steps in (('answers.jsonl', 500), ('batches.jsonl', 6000)):
                (out/n).write_text(''.join(json.dumps(json.loads(x) | dict(steps=steps)) + '\n' for x in (out/n).read_text().splitlines()))
            self.alter(out/'receipt.json', answers=fixture.digest(out/'answers.jsonl'))
        for why, spoil in (('open runs', dearer), ('the runs', lambda runs: self.alter(runs/'examples-steps'/STOCK/'batches.jsonl', prefill_ns=1))):
            with self.subTest(why), self.assertRaisesRegex(ValueError, why + ' are not what was published'):
                self.final(spoil=spoil)
            for folder in ('runs', 'screen'):
                shutil.rmtree(self.root/folder)

    def test_stock_s_own_prompts_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'same prompts'):
            self.final(more=dict(prompts='p'))

    def test_a_file_that_did_not_qualify_is_not_compared(self):
        with self.assertRaisesRegex(ValueError, 'did not qualify'):
            self.final(file_wrong=IDS[:1])

    def test_prompts_of_another_length_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'these questions with its examples'):
            reader.same_questions('one', {'a': dict(prompt_tokens=700)}, {'a': dict(prompt_tokens=280)})
        with self.assertRaisesRegex(ValueError, 'these questions with its examples'):
            reader.same_questions('one', {'b': dict(prompt_tokens=663)}, {'a': dict(prompt_tokens=280)})

    def test_runs_that_are_not_the_plans_are_refused(self):
        rows = [OPEN[i] for i in OPEN]
        self.write('steps', rows)
        reader.lock(['steps'], self.root/'runs')
        for bad in (dict(window=1152), dict(data='x'), dict(adapter='x'), dict(adapter_in='file'), dict(weights_moved=dict(moved=1)), dict(worker='x'),
                    dict(level='0.2'), dict(parity=reader.fresh.LOCKED['parity'] | dict(cached=9e-5)), dict(answers='x'), dict(count=119), dict(orders=[]),
                    dict(serve_ns=0), dict(switch_ns=5)):
            shutil.rmtree(self.root/'runs')
            with self.subTest(bad), self.assertRaises(ValueError):
                self.write('steps', rows, **bad)
                reader.lock(['steps'], self.root/'runs')


class Pins(unittest.TestCase):
    def test_the_runs_use_stage_1_s_inputs(self):
        ours = {'long_check.py', *(d + s + '.jsonl' for d in ('', 'dev-') for s in reader.ADDED)}
        self.assertEqual({n for n, d in reader.PINS.items() if reader.fresh.PINS.get(n) != d}, ours)
        self.assertEqual(reader.PINS['long_check.py'], reader.digest(HERE/'long_check.py'))

    def test_the_launcher_gives_each_style_the_same_room(self):
        text = (HERE/'examples.sh').read_text()
        for style, added in reader.ADDED.items():
            self.assertIn(f'  {style}|dev-{style}) window={1152 + added} ;;', text)
        self.assertEqual(set(reader.ADDED), {*examples.STYLES, 'taught'})


if __name__ == '__main__':
    unittest.main()
