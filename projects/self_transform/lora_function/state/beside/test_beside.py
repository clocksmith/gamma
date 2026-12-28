"""beside.py on the pinned engine's own code with made-up weights of the real shapes, and read.py's rule on made-up runs.

The experts are stood in for, since the change isn't in them. Needs torch and about 4 GB. No question, answer or key of ours is read.
"""
import contextlib
import ctypes
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), *(str(ROOT/x) for x in ('lora_function', 'lora_function/char', 'lora_function/ceam', 'helper_screen', 'inkling_cpu_v1', 'inkling_warp_v12/turns', 'wgsl'))]
import read  # noqa: E402
try:
    import torch
    with patch.object(ctypes, 'CDLL', lambda _: types.SimpleNamespace(expert=types.SimpleNamespace())):
        import cpu
    import beside
    import compact
    import generate
    import passes
    import think
except ImportError as missing:
    torch = None
    print('without the engine:', missing)

GRID = 1 << 23
MARKS = [1, 2, 3, 4, 5]  # think, end, model, text, stop


class Words:
    """Stands in for the embedding: any token has a vector."""

    def __getitem__(self, ids):
        return torch.stack([torch.randn(2304, generator=torch.Generator().manual_seed(int(i))) for i in ids])


class Tok:
    seen = {}

    def encode(self, text, **_):
        ids = [100 + b for b in sha256(text.encode()).digest()[:20]]
        self.seen[tuple(ids)] = text
        return types.SimpleNamespace(ids=ids)

    def decode(self, ids, **_):
        return self.seen.get(tuple(ids)) or ' '.join(map(str, ids))


def toy():
    """The engine's model with 24 made-up layers. Stored weights lie on the grid, but for a few that the file has to leave alone."""
    rng = torch.Generator().manual_seed(3)

    def w(*shape, scale=.02):
        return (torch.randn(*shape, generator=rng) * scale * GRID).round() / GRID
    model = passes.Folded.__new__(passes.Folded)
    model.layers = []
    for i in range(24):
        full, x = i % 6 == 5, {}
        for site, (_, inputs, outputs) in beside.bins.adapter.SITES.items():
            x[f'self_attn.{site}.weight'] = w(outputs, inputs)
        x['self_attn.q_proj.linear.weight'][0, :3] = torch.tensor([-0., 2.5, 1e-9])
        for n in 'kv':
            x[f'self_attn.{n}_proj.sconv.' + ('static_weight' if full else 'conv1d.weight')] = w(4, 1024) if full else w(1024, 1, 4)
            if full:
                x[f'self_attn.{n}_proj.sconv.weight_proj.weight'] = w(32, 2304)
        for n in ('q_', 'k_', 'v_') if full else ('',):
            x[n + 'input_layernorm.weight'] = 1 + w(2304)
        if full:
            x['attention_input.query'] = w(3, 2304)
        x |= {'self_attn.q_proj.norm.scale': 1 + w(24, 1), 'self_attn.relative_position_bias.norm.scale': 1 + w(24, 1), 'self_attn.relative_position_bias.proj': w(16, 1200),
              'self_attn.sink_proj.weight': w(24, 2304), 'post_attention_convolution.conv1d.weight': w(2304, 1, 4), 'mlp_input.query': w(1, 2304),
              'post_attention_layernorm.weight': 1 + w(2304), 'post_mlp_convolution.conv1d.weight': w(2304, 1, 4)}
        if 6 <= i < 18:
            for n in ('q', 'k', 'v', 'mlp'):
                x |= {f'{n}_message_gate.down_proj.weight': w(8, 4608), f'{n}_message_gate.forget_gate_proj.weight': w(2304, 8), f'{n}_message_gate.message_gate_proj.weight': w(2304, 8)}
        model.layers.append(x)
    model.d = {'model.embed_tokens.weight': Words(), 'model.embed_tokens.embed_norm.weight': 1 + w(2304), 'model.message_input.qm_query': w(12, 2, 2304),
               'model.message_input.kv_query': w(12, 2, 2304), 'model.final_input.query': w(1, 2304), 'model.norm.weight': 1 + w(2304)}
    model.moe = lambda x, *_: torch.tanh(x)
    model.head = w(40, 2304, scale=1.)
    return model


def file(strength=.4):
    rng = torch.Generator().manual_seed(9)
    pairs = {(b, s): (torch.randn(2, i, generator=rng) * strength / i**.5, torch.randn(o, 2, generator=rng) * .02)
             for b in range(24) for s, (_, i, o) in beside.bins.adapter.SITES.items() if s in beside.bins.SITES}
    with patch.object(compact, 'choose', lambda strength, *_: dict.fromkeys(strength, 2)):
        return compact.pack(pairs, 1 << 30, 4)[0]


class NoLinux(beside.Memory if torch else object):
    def __init__(self):
        self.base = 0

    def added(self):
        return 7


@unittest.skipUnless(torch, 'needs torch')
class Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_grad_enabled(False)
        cls.model, cls.blob, cls.ids = toy(), file(), [7, 30, 12, 9, 25, 18, 33, 21]
        beside.Beside.blocks = beside.sided()

    def setUp(self):
        for p in (patch.object(beside, 'Memory', NoLinux), patch.object(cpu, 'guard', lambda _: None), patch.object(beside, 'WINDOW', 60), patch.object(beside, 'ANSWER', 5)):
            p.start()
            self.addCleanup(p.stop)
        self.held = beside.Session(self.model, self.blob)
        self.addCleanup(lambda: self.held.untouched('the test'))

    def test_the_two_forms_give_the_same_numbers_up_to_rounding(self):
        stock = self.model.read(self.ids)
        out = {f: self.held.use(f, lambda: self.model.read(self.ids), f)[0] for f in beside.FORMS}
        far, apart = float((out['written'] - stock).abs().max()), float((out['written'] - out['beside']).abs().max())
        self.assertGreater(far, .1)
        self.assertLess(apart, far / 200)
        self.assertGreater(apart, 0)

    def test_each_of_the_five_products_counts(self):
        """Without one kind's side product the forms part, so the test above would see a missing one."""
        whole = self.held.use('written', lambda: self.model.read(self.ids), 'w')[0]
        for site in beside.bins.SITES:
            def without():
                for x in self.model.layers:
                    x[f'self_attn.{site}.up'] = x[f'self_attn.{site}.up'] * 0
                return self.model.read(self.ids)
            got = self.held.use('beside', without, site)[0]
            self.assertGreater(float((got - whole).abs().max()), 1e-3, site)

    def test_the_pinned_reader_and_the_cached_one_both_carry_the_side_products(self):
        plain, pinned = self.held.use('beside', lambda: (self.model.read(self.ids), self.model.pinned(self.ids)), 'b')[0]
        self.assertLess(float((plain - pinned).abs().max()), 1e-4)

    def test_beside_leaves_the_stored_matrices_alone(self):
        self.held.use('beside', lambda: self.assertEqual(beside.bins.every(self.model.layers), self.held.start), 'b')

    def test_a_failure_inside_still_restores(self):
        for form in beside.FORMS:
            with self.assertRaises(ZeroDivisionError):
                self.held.use(form, lambda: 1 / 0, form)

    def test_a_change_left_behind_is_seen(self):
        x = self.model.layers[3]
        keep = x['self_attn.v_proj.linear.weight'][5, 5].clone()
        x['self_attn.v_proj.linear.weight'][5, 5] += 2**-20
        with self.assertRaisesRegex(ValueError, 'not restored'):
            self.held.untouched('x')
        x['self_attn.v_proj.linear.weight'][5, 5] = keep
        x['extra'] = 1
        with self.assertRaisesRegex(ValueError, 'not restored'):
            self.held.untouched('x')
        del x['extra']

    def run_session(self, out, tok=None):
        rows = [dict(id=f'q{n}', messages=[dict(role='system', content='s'), dict(role='user', content=f'question {n * 7919}')]) for n in range(25)]
        with contextlib.redirect_stdout(io.StringIO()) as said, patch.object(passes, 'qualify', lambda *_: dict(cached=1e-4)):
            receipt = beside.session(self.model, tok or Tok(), MARKS, rows, self.blob, [], out)
        self.assertNotIn('q1', said.getvalue())
        return receipt

    def read_back(self, folder, r):
        """The reader takes what the worker wrote, once the made-up weights' own hashes and counts stand in for Inkling's."""
        more = dict(file=read.PINS['r2b4.stlr'], data=read.PINS['requests.jsonl'], worker=read.PINS['beside.py'], decoder=read.PINS['generate.py'], threads=6, lanes=12, window=1152,
                    answer_cap=64, file_bytes=len(self.blob))
        (folder/'receipt.json').write_text(json.dumps(r | more))
        moved = next(b['moved'] for b in r['blocks'] if b['form'] == 'written')
        with patch.object(read, 'WEIGHTS', r['weights']), patch.object(read, 'MOVED', moved):
            self.assertEqual(read.check(folder)['same_tokens'], r['same_tokens'])

    def test_tokens_that_decode_alike_are_still_told_apart(self):
        class Blind(Tok):
            def decode(self, ids, **_):
                return self.seen.get(tuple(ids)) or 'same'
        true = beside.factors
        with tempfile.TemporaryDirectory() as tmp, patch.object(beside, 'factors', lambda c: (true(c)[0], true(c)[1] * -8)):
            self.assertLess(max(self.run_session(Path(tmp), Blind())['same_tokens']), 12)

    def test_a_whole_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_session(Path(tmp))
            self.assertEqual([(b['questions'], b['form'], b['how']) for b in r['blocks'] if b['how'] == 'natural'],
                             [(0, 'written', 'natural'), (0, 'beside', 'natural'), (1, 'beside', 'natural'), (1, 'written', 'natural')])
            self.assertTrue(all(b['steps'] > 24 and b['in_ns'] > 0 and b['out_ns'] > 0 for b in r['blocks']))
            self.assertEqual({b['tensor_bytes'] for b in r['blocks'] if b['form'] == 'written'}, {24 * 2 * (5376 + 3328 + 3328 + 5376 + 2688) + 240 * 8})
            self.assertEqual({b['tensor_bytes'] for b in r['blocks'] if b['form'] == 'beside'}, {24 * 2 * 4 * (5376 + 3328 + 3328 + 5376 + 2688)})
            self.assertGreater(r['dispatch']['all_ns'], r['dispatch']['calls_ns'])
            self.assertGreater(r['dispatch']['rank32_ns'], r['dispatch']['all_ns'])
            self.read_back(Path(tmp), r)

    def test_other_tokens_are_replayed_at_once_on_the_first_form_s(self):
        """The side products point the other way and are stronger, so the tokens part. The replay has to write the first form's."""
        true = beside.factors
        with tempfile.TemporaryDirectory() as tmp, patch.object(beside, 'factors', lambda c: (true(c)[0], true(c)[1] * -8)):
            r = self.run_session(Path(tmp))
            self.assertLess(max(r['same_tokens']), 12)
            order = [(b['questions'], b['form'], b['how']) for b in r['blocks']]
            self.assertEqual(order, [(0, 'written', 'natural'), (0, 'beside', 'natural'), (0, 'beside', 'replay'), (1, 'beside', 'natural'), (1, 'written', 'natural'), (1, 'written', 'replay')])
            for one, again in ((0, 2), (3, 5)):
                self.assertEqual(*(beside.said(Path(tmp)/f"{b['block']}-{b['form']}") for b in (r['blocks'][one], r['blocks'][again])))
            self.read_back(Path(tmp), r)


def block(n, q, form, how='natural', decode=300, switch=3, **more):
    return dict(block=n, questions=q, form=form, how=how, requests=12, steps=3000, in_ns=int(switch * 1e9), out_ns=int(switch * 1e9), prefill_ns=int(150e9), decode_ns=int(decode * 1e9),
                check_ns=1, tensor_bytes=0, switch_added_bytes=1, block_added_bytes=1, load=1., moved=read.MOVED if form == 'written' else None) | more


def four(written=300, beside=300, **more):
    return [block(1, 0, 'written', decode=written, **more), block(2, 0, 'beside', decode=beside, switch=.01), block(3, 1, 'beside', decode=beside, switch=.01), block(4, 1, 'written', decode=written, **more)]


class Rule(unittest.TestCase):
    def write(self, blocks, other=(), lane=None, **more):
        """Twelve lanes of 250 steps. In the blocks named in `other` the first lane thinks other tokens. `lane` changes one row of block 1."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        for b in blocks:
            here, ids = folder/f"{b['block']}-{b['form']}", [f"{b['questions']}-{n}" for n in range(12)]
            here.mkdir()
            rows = [dict(id=i, steps=250, ended=True, answer_tokens=2, think=dict(started=True, closed=True, tokens=244)) for i in ids]
            rows[0] |= lane or {} if b['block'] == 1 else {}
            tokens = {i: [[9 if b['block'] in other and i == ids[0] else 7] * 244, [1, 2]] for i in ids}
            for key, name, text in (('answers', 'answers.jsonl', ''.join(json.dumps(x) + '\n' for x in rows)), ('tokens', 'private_tokens.json', json.dumps(tokens))):
                (here/name).write_text(text)
                b.setdefault(key, sha256(text.encode()).hexdigest())
        r = dict(blocks=blocks, file=read.PINS['r2b4.stlr'], data=read.PINS['requests.jsonl'], worker=read.PINS['beside.py'], decoder=read.PINS['generate.py'], weights=read.WEIGHTS,
                 threads=6, lanes=12, window=1152, answer_cap=64, stock_repeated=True, same_tokens=[12, 12], same_answers=[12, 12], file_bytes=1, apart=0., far={}, dispatch=dict(all_ns=12e6, rank32_ns=60.1e6), stock_numbers_equal=True)
        (folder/'receipt.json').write_text(json.dumps(r | more))
        return folder

    def test_level_forms_stop_the_spending(self):
        self.assertEqual(read.check(self.write(four()))['follows'], 'stop spending on the written-in form')

    def test_switching_is_charged(self):
        out = read.check(self.write(four()))
        self.assertAlmostEqual(out['sets'][0]['natural']['written'] - out['sets'][0]['natural']['beside'], 5.98)

    def test_a_lead_needs_both_sets(self):
        self.assertEqual(read.check(self.write(four(written=260)))['follows'], 'look into the runner first')
        blocks = four(written=260)
        blocks[3]['decode_ns'] = int(300e9)
        self.assertEqual(read.check(self.write(blocks))['follows'], 'stop spending on the written-in form')

    def test_just_under_the_line_is_no_lead(self):
        self.assertEqual(read.follows([.0499, .3]), 'stop spending on the written-in form')
        self.assertEqual(read.follows([.05, .05]), 'look into the runner first')

    def test_other_tokens_are_judged_on_the_replay(self):
        blocks = four(written=260)
        blocks = [*blocks[:2], block(3, 0, 'beside', 'replay', decode=260, switch=.01), *(dict(b, block=b['block'] + 1) for b in blocks[2:])]
        go = lambda blocks, **more: read.check(self.write([dict(b) for b in blocks], **more))  # noqa: E731
        out = go(blocks, other=[2], same_tokens=[11, 12])
        self.assertLess(out['leads'][0], 0)
        self.assertGreater(out['leads_natural'][0], .05)
        for bad in (dict(blocks=blocks), dict(blocks=four(), same_tokens=[11, 12]), dict(blocks=blocks, same_tokens=[11, 12]), dict(blocks=four(), other=[2]),
                    dict(blocks=blocks, other=[2, 3], same_tokens=[11, 12]), dict(blocks=blocks, other=[2], same_tokens=[11, 12], same_answers=[11, 12])):
            with self.subTest(list(bad)), self.assertRaises(ValueError):
                go(**bad)

    def test_steps_have_to_add_up(self):
        for bad in (dict(steps=249), dict(answer_tokens=3), dict(steps=251, answer_tokens=3), dict(think=dict(started=False, closed=False, tokens=244)), dict(id='0-1')):
            with self.subTest(bad), self.assertRaisesRegex(ValueError, 'add up'):
                read.check(self.write(four(), lane=bad))
        for steps in (1, 2999, 3001):
            with self.subTest(steps), self.assertRaisesRegex(ValueError, 'add up'):
                read.check(self.write(four(steps=steps)))

    def test_a_set_with_two_answers_between_the_forms_is_no_tie(self):
        rows = [dict(questions=q, form=f, how=h, right=n) for q, f, h, n in ((0, 'written', 'natural', 12), (0, 'beside', 'natural', 11), (1, 'beside', 'natural', 10), (1, 'written', 'natural', 12),
                                                                          (1, 'written', 'replay', 10))]
        self.assertEqual([x['reads_as'].split(':')[0] for x in read.quality(rows)], ['a tie', 'not a tie'])

    def test_the_side_products_as_a_share_of_a_step(self):
        out = read.check(self.write(four(), dispatch=dict(all_ns=12e6, rank32_ns=60.1e6)))  # a step of 12 took 1.2 s
        self.assertAlmostEqual(out['side_share_of_a_step']['all'], .01)
        self.assertTrue(out['rank32_could_still_matter'])
        self.assertFalse(read.check(self.write(four(), dispatch=dict(rank32_ns=59.9e6)))['rank32_could_still_matter'])

    def test_other_runs_are_refused(self):
        for bad in (dict(file='x'), dict(data='x'), dict(worker='x'), dict(decoder='x'), dict(weights='x'), dict(threads=8), dict(stock_repeated=False)):
            with self.subTest(bad), self.assertRaises(ValueError):
                read.check(self.write(four(), **bad))
        for bad in (dict(moved=None), dict(requests=11), dict(in_ns=0), dict(answers='x')):
            with self.subTest(bad), self.assertRaises(ValueError):
                read.check(self.write(four(**bad)))
        with self.assertRaises(ValueError):
            read.check(self.write(four()[::-1]))


class Pins(unittest.TestCase):
    def test_what_runs_is_what_ran_before(self):
        before = {n: d for d, n in (x.split() for x in (HERE.parent/'even'/'EVEN.sha256').read_text().splitlines())}
        for name, digest in read.PINS.items():
            self.assertEqual(digest, sha256((HERE/name).read_bytes()).hexdigest() if name in ('beside.py', 'beside.sh') else before[name], name)
        self.assertEqual(set(before) - set(read.PINS), {'r1b8.stlr', 'r3b3.stlr', 'r4b2.stlr', 'r8b1.stlr', 'state/adapter_config.json', 'state/adapter_model.safetensors'})


if __name__ == '__main__':
    unittest.main()
