"""quick.py's prompt and loader, and quick_read.py's table. The worker's own modules are stood in for; no real answer is read."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest

import quick_read

HERE = Path(__file__).resolve().parent
try:
    import torch
except ImportError:
    torch = None
if torch:
    sys.path.insert(0, str(HERE/'char'))
    import adapter
    NAMES = dict(ask=(), cpu=(), generate=(), passes=(), common=('check', 'clock', 'log', 'sha', 'write'), inkling=('TOKENIZER',))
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
class Prompt(unittest.TestCase):
    def test_the_effort_level_follows_the_system_turn_as_the_template_puts_it(self):
        self.assertEqual(quick.text(row(('system', 'Be brief.'), ('user', 'Q?')), '0.2'),
                         '<|message_system|><|content_text|>Be brief.<|end_message|><|message_system|><|content_text|>Thinking effort level: 0.2<|end_message|>'
                         '<|message_user|><|content_text|>Q?<|end_message|><|message_model|>')

    def test_no_system_turn(self):
        self.assertTrue(quick.text(row(('user', 'Q?')), '0').startswith('<|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|>'))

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
        for lead, cheaper, want in ((6, False, 'keep'), (5, False, 'tie: go to 64'), (2, False, 'tie: go to 64'), (1, False, 'drop'), (0, False, 'drop'), (-1, True, 'keep, for cost'),
                                    (3, True, 'keep, for cost'), (-2, True, 'drop')):
            with self.subTest(lead=lead, cheaper=cheaper):
                self.assertEqual(quick_read.verdict(lead, 32, cheaper), want)

    def test_larger_rounds_need_a_larger_lead(self):
        self.assertEqual([quick_read.verdict(7, n, False) for n in (32, 64, 128)], ['keep', 'tie: go to 128', 'tie at 128: the owner decides'])
        with self.assertRaises(ValueError):
            quick_read.verdict(7, 40, False)


class Read(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.round, self.ids = Path(folder.name), [f'q{n:02}' for n in range(32)]

    def arm(self, name, steps, **more):
        (self.round/name).mkdir()
        raw = ''.join(json.dumps(dict(id=i, answer='a', ended=True, steps=steps + n % 3, think=dict(started=True))) + '\n' for n, i in enumerate(self.ids)).encode()
        (self.round/name/'answers.jsonl').write_bytes(raw)
        same = dict.fromkeys(('data', 'prompts', 'weights', 'level', 'window', 'answer_cap', 'orders', 'worker', 'decoder', 'installer', 'model'), 'same')
        (self.round/name/'receipt.json').write_text(json.dumps(same | dict(count=32, answers=sha256(raw).hexdigest(), steps=sum(steps + n % 3 for n in range(32)), serve_ns=10**9,
                                                                        adapter='x' if name == 'lora' else None) | more))

    def marks(self, stock, lora):
        return {'stock': {i: n < stock for n, i in enumerate(self.ids)}, 'lora': {i: n < lora for n, i in enumerate(self.ids)}}

    def test_a_large_gain_is_kept(self):
        self.arm('stock', 100), self.arm('lora', 120)
        out = quick_read.read(self.round, self.marks(12, 20))
        self.assertEqual((out['verdict'], out['lead'], out['gained'], out['lost']), ('keep', 8, self.ids[12:20], []))

    def test_the_same_answers_in_fewer_steps_are_kept_for_cost(self):
        self.arm('stock', 400), self.arm('lora', 200)
        self.assertEqual(quick_read.read(self.round, self.marks(31, 30))['verdict'], 'keep, for cost')

    def test_the_same_answers_in_the_same_steps_are_dropped(self):
        self.arm('stock', 200), self.arm('lora', 200)
        self.assertEqual(quick_read.read(self.round, self.marks(31, 31))['verdict'], 'drop')

    def test_a_missing_mark_or_one_that_is_not_true_or_false_is_refused(self):
        self.arm('stock', 200), self.arm('lora', 200)
        short, odd = self.marks(3, 3), self.marks(3, 3)
        short['lora'].pop('q00')
        odd['stock']['q00'] = 1
        for bad in (short, odd, {'stock': short['stock']}):
            with self.assertRaises(ValueError):
                quick_read.read(self.round, bad)

    def test_arms_from_two_rounds_are_refused(self):
        self.arm('stock', 200), self.arm('lora', 200, data='other')
        with self.assertRaisesRegex(ValueError, 'one round'):
            quick_read.read(self.round, self.marks(3, 3))

    def test_changed_answers_are_refused(self):
        self.arm('stock', 200), self.arm('lora', 200)
        path = self.round/'lora'/'answers.jsonl'
        path.write_text(path.read_text().replace('"a"', '"b"', 1))
        with self.assertRaisesRegex(ValueError, 'recorded'):
            quick_read.read(self.round, self.marks(3, 3))


if __name__ == '__main__':
    unittest.main()
