"""quick.py's prompt and loader, and quick_read.py's table. The worker's own modules are stood in for; no real answer is read."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

import quick_read

HERE = Path(__file__).resolve().parent
try:
    import torch
except ImportError:
    torch = None
if torch:
    sys.path.insert(0, str(HERE/'char'))
    import adapter
    NAMES = dict(ask=(), cpu=(), generate=(), passes=(), shared=(), common=('check', 'clock', 'log', 'sha', 'write'), inkling=('TOKENIZER',))
    real = {n: sys.modules.get(n) for n in (*NAMES, 'think')}
    sys.modules.update({n: types.SimpleNamespace(**dict.fromkeys(x)) for n, x in NAMES.items()})
    sys.modules['think'] = types.SimpleNamespace(THINK='<|content_thinking|>', END='<|end_message|>', MODEL='<|message_model|>', TEXT='<|content_text|>')

    def refuse(ok, why):
        if not ok:
            raise ValueError(why)
    sys.modules['common'].check = refuse
    import quick
    for n, module in real.items():
        sys.modules.pop(n) if module is None else sys.modules.update({n: module})


def row(*messages):
    return dict(id='x', messages=[dict(role=r, content=c) for r, c in messages])


@unittest.skipUnless(torch, 'needs torch')
class Engine(unittest.TestCase):
    def test_a_module_whose_file_does_not_exist_is_not_ours(self):
        """torch.classes says its file is `_classes.py`, which resolves into the folder the run starts from."""
        odd = types.ModuleType('odd')
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(sys.modules, odd=odd), mock.patch.object(quick, 'sha', lambda f: f.name):
            here = Path(folder).resolve()
            (here/'expert.so').touch()
            (here/'ours.py').touch()
            ours = types.ModuleType('ours')
            ours.__file__ = str(here/'ours.py')
            odd.__file__ = str(here/'_classes.py')
            with mock.patch.dict(sys.modules, ours=ours), mock.patch.object(quick, '__file__', str(here/'quick.py')):
                self.assertEqual(set(quick.engine()), {'expert.so', 'ours.py'})


@unittest.skipUnless(torch, 'needs torch')
class Prompt(unittest.TestCase):
    def test_the_effort_level_follows_the_system_turn_as_the_template_puts_it(self):
        self.assertEqual(quick.text(row(('system', 'Be brief.'), ('user', 'Q?')), '0.2'),
                         '<|message_system|><|content_text|>Be brief.<|end_message|><|message_system|><|content_text|>Thinking effort level: 0.2<|end_message|>'
                         '<|message_user|><|content_text|>Q?<|end_message|><|message_model|>')

    def test_no_system_turn(self):
        self.assertTrue(quick.text(row(('user', 'Q?')), '0').startswith('<|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|>'))

    def test_solved_examples_are_earlier_turns_after_the_effort_level(self):
        shown = [dict(question='A?', thought='hm', answer='1'), dict(question='B?', thought=None, answer='2')]
        self.assertEqual(quick.text(row(('system', 'Be brief.'), ('user', 'Q?')), '0.7', shown),
                         '<|message_system|><|content_text|>Be brief.<|end_message|><|message_system|><|content_text|>Thinking effort level: 0.7<|end_message|>'
                         '<|message_user|><|content_text|>A?<|end_message|><|message_model|><|content_thinking|>hm<|end_message|><|message_model|><|content_text|>1<|end_message|><|content_model_end_sampling|>'
                         '<|message_user|><|content_text|>B?<|end_message|><|message_model|><|content_text|>2<|end_message|><|content_model_end_sampling|>'
                         '<|message_user|><|content_text|>Q?<|end_message|><|message_model|>')
        for bad in ({'question': 'A?', 'answer': '1'}, dict(question='A?', thought='<|end_message|>', answer='1')):
            with self.assertRaises(ValueError):
                quick.text(row(('user', 'Q?')), '0', [bad])

    def test_turns_we_cannot_render_are_refused(self):
        for bad in (row(('user', 'a'), ('system', 'b')), row(('user', 'a'), ('assistant', 'b'), ('user', 'c')), row(('system', 'a')), row(('user', 'a <|end_message|>'))):
            with self.subTest(bad), self.assertRaises(ValueError):
                quick.text(bad, '0')


@unittest.skipUnless(torch, 'needs torch')
class Loader(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def make(self, sites=('q_proj.linear', 'o_proj.gate_proj'), extra=(), drop=None, zero=False, **config):
        tensors = {}
        for block in range(24):
            for site in sites:
                _, inputs, outputs = adapter.SITES[site]
                at = f'base_model.model.model.language_model.layers.{block}.self_attn.{site}.lora_'
                tensors[at + 'A.weight'], tensors[at + 'B.weight'] = torch.ones(2, inputs), torch.full((outputs, 2), 0. if zero else 1.)
        tensors |= {k: torch.ones(2, 2) for k in extra}
        tensors.pop(drop, None)
        head, body = {}, b''
        for k, v in tensors.items():
            raw = v.numpy().tobytes()
            head[k], body = dict(dtype='F32', shape=list(v.shape), data_offsets=[len(body), len(body) + len(raw)]), body + raw
        raw = json.dumps(head).encode()
        (self.folder/'adapter_model.safetensors').write_bytes(len(raw).to_bytes(8, 'little') + raw + body)
        (self.folder/'adapter_config.json').write_text(json.dumps(dict(peft_type='LORA', r=2, lora_alpha=6) | config))
        return quick.pairs(self.folder)

    def test_it_finds_the_sites_and_scales_them(self):
        out, image = self.make()
        self.assertEqual((len(out), image), (48, 0))
        self.assertEqual(float(out[3, 'q_proj.linear'][1][0, 0]), 3.)

    def test_both_names_for_the_text_model_and_both_styles_of_site(self):
        for style, block, site in (('llm', 'attn', 'wq_du'), ('model.language_model', 'self_attn', 'q_proj.linear'), ('language_model', 'attn', 'wq_du')):
            self.assertEqual(quick.NAME.fullmatch(f'base_model.model.{style}.layers.7.{block}.{site}.lora_B.weight').groups(), ('7', site, 'B'))
        self.assertIsNone(quick.NAME.fullmatch('base_model.model.vision.layers.7.attn.wq_du.lora_B.weight'))

    def test_image_weights_are_left_out_and_counted(self):
        out, image = self.make(extra=['base_model.model.model.vision_tower.merger.linear_1.lora_A.weight', 'base_model.model.model.vision_tower.merger.linear_1.lora_B.weight'])
        self.assertEqual((len(out), image), (48, 2))

    def test_a_weight_it_cannot_install_is_an_error(self):
        for extra in ('base_model.model.model.language_model.layers.3.mlp.experts.0.down_proj.lora_A.weight', 'base_model.model.lm_head.lora_A.weight'):
            with self.subTest(extra), self.assertRaisesRegex(ValueError, 'cannot install'):
                self.make(extra=[extra])

    def test_a_missing_weight_a_dead_lora_and_odd_settings_are_errors(self):
        for bad in (dict(drop='base_model.model.model.language_model.layers.3.self_attn.q_proj.linear.lora_A.weight'), dict(zero=True), dict(use_dora=True), dict(use_rslora=True)):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.make(**bad)


class Table(unittest.TestCase):
    def test_the_rows(self):
        for gained, lost, cheaper, want in ((7, 1, False, 'keep'), (6, 0, False, 'keep'), (6, 1, False, 'tie: go to 64'), (2, 0, False, 'tie: go to 64'), (1, 0, False, 'drop'),
                                            (3, 3, False, 'drop'), (1, 2, True, 'keep, for cost'), (3, 0, True, 'keep, for cost'), (0, 2, True, 'drop')):
            with self.subTest(gained=gained, lost=lost, cheaper=cheaper):
                self.assertEqual(quick_read.verdict(gained, lost, 32, cheaper), want)

    def test_a_lead_of_six_among_many_differences_is_only_a_tie(self):
        self.assertGreater(quick_read.luck(11, 5), quick_read.LUCK)
        self.assertEqual(quick_read.verdict(11, 5, 32, False), 'tie: go to 64')

    def test_luck_is_the_exact_tail(self):
        self.assertEqual([quick_read.luck(*x) for x in ((0, 0), (1, 0), (7, 1), (0, 3))], [1., .5, 9 / 256, 1.])

    def test_luck_keeps_a_lora_no_better_than_stock_at_most_one_time_in_twenty(self):
        from math import comb
        for count in quick_read.KEEP:
            for differ in range(1, count + 1):
                kept = sum(comb(differ, g) for g in range(differ + 1) if quick_read.verdict(g, differ - g, count, False) == 'keep') / 2**differ
                self.assertLessEqual(kept, 0.05)

    def test_larger_rounds_need_a_larger_lead(self):
        self.assertEqual([quick_read.verdict(7, 0, n, False) for n in (32, 64, 128)], ['keep', 'tie: go to 128', 'tie at 128: the owner decides'])
        with self.assertRaises(ValueError):
            quick_read.verdict(7, 0, 40, False)


PINS = {'requests.jsonl': 'd', 'examples.jsonl': 'x', 'lora/adapter_model.safetensors': 'l', 'lora/adapter_config.json': 'c', 'quick.py': 'q', 'generate.py': 'g', 'expert.so': 'e'}
GOOD = dict(prompts='p', weights='w', level='0.2', prefill=False, window=3072, answer_cap=64, lanes=12, threads=6, data='d', modules={'quick.py': 'q', 'generate.py': 'g', 'expert.so': 'e'},
            orders=[['stock', 'strong', 'lora'], ['strong', 'lora', 'stock'], ['lora', 'stock', 'strong']], parity=dict(three_pass=0., cached=1e-4, lanes=2, positions=6), switch_ns=1,
            **{k: quick_read.LOCKED[k] for k in ('model', 'tokenizer', 'torch')})
OWN = dict(stock=dict(adapter=None, adapter_config=None, examples=None), strong=dict(adapter=None, adapter_config=None, examples='x', level='0.7', prompts='longer', window=4000),
           few=dict(adapter=None, adapter_config=None, examples='x', prompts='shown', window=3900), lora=dict(adapter='l', adapter_config='c', examples=None))
THREE = 'stock', 'strong', 'lora'


class Read(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.round, self.ids = Path(folder.name), [f'q{n:02}' for n in range(32)]

    def arm(self, name, steps, seconds=None, ids=None, **more):
        out = self.round/name
        out.mkdir(exist_ok=True)
        lines = [dict(id=i, answer='a', ended=True, steps=steps + n % 3, think=dict(started=True, closed=True)) for n, i in enumerate(ids or self.ids)]
        (out/'answers.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in lines))
        (out/'batches.jsonl').write_text('{}\n')
        (out/'receipt.json').write_text(json.dumps(GOOD | OWN[name] | dict(arm=name, count=32, answers=sha256((out/'answers.jsonl').read_bytes()).hexdigest(), serve_ns=(seconds or steps) * 10**9,
                                                                          batches=sha256(b'{}\n').hexdigest(), steps=more.pop('total', None) or sum(x['steps'] for x in lines)) | more))

    def arms(self, stock=200, strong=400, lora=200):
        self.arm('stock', stock), self.arm('strong', strong), self.arm('lora', lora)

    def read(self, stock, strong, lora, marks=None):
        """Each number is how many of the first questions that arm gets right."""
        return quick_read.read(self.round, marks or {a: {i: n < right for n, i in enumerate(self.ids)} for a, right in zip(THREE, (stock, strong, lora))}, PINS)

    def test_a_large_gain_over_strong_stock_is_kept(self):
        self.arms(lora=500)
        out = self.read(10, 14, 22)
        self.assertEqual((out['verdict'], out['rival'], out['against']['strong']['lead'], out['against']['strong']['gained']), ('keep', 'strong', 8, self.ids[14:22]))

    def test_a_large_gain_over_weak_stock_alone_is_not(self):
        self.arms(lora=500)
        out = self.read(10, 22, 22)
        self.assertEqual((out['verdict'], out['against']['stock']['lead']), ('drop', 12))

    def test_when_examples_hurt_the_plain_arm_is_the_rival(self):
        self.arms(lora=500)
        out = self.read(22, 10, 22)
        self.assertEqual((out['verdict'], out['rival']), ('drop', 'stock'))

    def test_the_answers_of_strong_stock_for_less_are_kept_for_cost(self):
        self.arms()
        self.assertEqual(self.read(12, 31, 30)['verdict'], 'keep, for cost')

    def test_a_lora_no_cheaper_than_plain_stock_is_dropped_when_strong_stock_gets_one_more(self):
        for lora in (200, 350):
            self.arms(lora=lora)
            out = self.read(31, 32, 31)
            self.assertEqual((out['verdict'], out['rival'], out['against']['strong']['cheaper'], out['cheaper']), ('drop', 'strong', True, False))
        self.arms(lora=100)
        self.assertEqual(self.read(31, 32, 31)['verdict'], 'keep, for cost')

    def test_the_same_answers_in_the_same_steps_are_dropped(self):
        self.arms(strong=200)
        self.assertEqual(self.read(12, 31, 31)['verdict'], 'drop')

    def test_cheap_answers_that_are_mostly_wrong_or_slower_are_not_kept_for_cost(self):
        self.arms(stock=400)
        self.assertEqual([self.read(n, n, n)['verdict'] for n in (0, 15, 16)], ['drop', 'drop', 'keep, for cost'])
        self.arm('lora', 200, seconds=900)
        self.assertEqual(self.read(31, 31, 31)['verdict'], 'drop')

    def test_a_missing_mark_or_one_that_is_not_true_or_false_is_refused(self):
        self.arms()
        for change in (lambda m: m['lora'].pop('q00'), lambda m: m['stock'].update(q00=1), lambda m: m.pop('strong')):
            marks = {a: dict.fromkeys(self.ids, True) for a in THREE}
            change(marks)
            with self.assertRaises(ValueError):
                self.read(0, 0, 0, marks)

    def test_a_receipt_that_is_not_the_pinned_round_is_refused(self):
        self.arms()
        parity = GOOD['parity']
        for bad in (dict(data='x'), dict(adapter='x'), dict(adapter=None), dict(adapter_config='x'), dict(examples='x'), dict(modules={}), dict(modules=GOOD['modules'] | {'more.py': 'm'}), dict(model='x'),
                    dict(torch='x'), dict(arm='stock'), dict(orders=[]), dict(orders=GOOD['orders'][:2]), dict(lanes=6), dict(parity=parity | dict(three_pass=1e-9)), dict(parity=parity | dict(three_pass=False)),
                    dict(parity=parity | dict(cached=0.)), dict(parity=parity | dict(lanes=0)), dict(count=31), dict(total=1), dict(batches='x'), dict(answers='x'), dict(switch_ns=-1), dict(serve_ns=0),
                    dict(prompts='x'), dict(weights='x'), dict(prefill=True), dict(level='0'), dict(window=1)):
            self.arm('lora', 200, **bad)
            with self.subTest(bad), self.assertRaises(ValueError):
                self.read(3, 3, 3)

    def test_strong_stock_must_be_the_stronger_arm(self):
        for bad in (dict(level='0.2'), dict(level='0.1'), dict(examples=None), dict(prompts='p'), dict(window=3072), dict(prefill=True), dict(adapter='l')):
            self.arms()
            self.arm('strong', 400, **bad)
            with self.subTest(bad), self.assertRaises(ValueError):
                self.read(3, 3, 3)

    def cheap(self, arms, right, few=150, lora=200, **bad):
        """A round with the cheap arm, stock at the LoRA's effort with the examples."""
        turns = [arms[n % len(arms):] + arms[:n % len(arms)] for n in range(3)]
        for a in arms:
            self.arm(a, dict(stock=300, strong=400, few=few, lora=lora)[a], orders=turns, **(bad if a == 'few' else {}))
        return self.read(0, 0, 0, {a: {i: n < k for n, i in enumerate(self.ids)} for a, k in zip(arms, right)})

    def test_a_lora_that_costs_more_than_the_cheap_arm_is_dropped(self):
        four = ['stock', 'strong', 'few', 'lora']
        self.assertEqual(self.cheap(four, (12, 31, 30, 31))['verdict'], 'drop')
        self.assertEqual(self.cheap(four, (12, 31, 30, 31), few=250)['verdict'], 'keep, for cost')
        self.assertEqual(self.cheap(four, (12, 31, 20, 31))['verdict'], 'keep, for cost')

    def test_a_round_can_leave_out_strong_stock(self):
        out = self.cheap(['stock', 'few', 'lora'], (10, 14, 22))
        self.assertEqual((out['verdict'], out['rival'], set(out['against'])), ('keep', 'few', {'stock', 'few'}))
        self.assertEqual(self.cheap(['stock', 'few', 'lora'], (10, 22, 22))['verdict'], 'drop')

    def test_the_cheap_arm_runs_at_the_authors_setting_with_the_examples(self):
        for bad in (dict(level='0.7'), dict(prefill=True), dict(examples=None), dict(prompts='p'), dict(window=3072), dict(adapter='l')):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.cheap(['stock', 'few', 'lora'], (3, 3, 3), **bad)

    def test_shared_openings_must_be_checked_and_the_same_in_every_arm(self):
        whole = dict(share='Q: ', shared_gap=1e-5, shared_tokens=900)
        marks = {a: dict.fromkeys(self.ids, True) for a in THREE}

        def arms(lora):
            for a in THREE:
                self.arm(a, 200, **(lora if a == 'lora' else whole))
            return self.read(0, 0, 0, marks)
        self.assertEqual(arms(whole)['verdict'], 'drop')
        for bad in (dict(share='A: '), dict(share=None), dict(share=None, shared_gap=None, shared_tokens=None), dict(shared_gap=None), dict(shared_gap=1e-2), dict(shared_gap=-1.), dict(shared_gap=float('nan')),
                    dict(shared_gap=0), dict(shared_tokens=0), dict(shared_tokens=None), dict(shared_tokens=True)):
            with self.subTest(bad), self.assertRaises(ValueError):
                arms(whole | bad)

    def test_an_arm_that_ran_cannot_be_left_out_of_the_marks(self):
        self.cheap(['stock', 'strong', 'few', 'lora'], (12, 31, 30, 31))
        for left in (THREE, ('stock', 'few', 'lora'), ('stock', 'lora'), ('few', 'lora')):
            with self.subTest(left), self.assertRaises(ValueError):
                self.read(0, 0, 0, {a: dict.fromkeys(self.ids, True) for a in left})

    def test_a_repeated_answer_is_refused(self):
        self.arms()
        self.arm('lora', 200, ids=[*self.ids, 'q00'])
        with self.assertRaisesRegex(ValueError, 'recorded'):
            self.read(3, 3, 3)


if __name__ == '__main__':
    unittest.main()
