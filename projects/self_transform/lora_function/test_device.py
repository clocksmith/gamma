"""device.py's expert layer against the plain definition and, where a C compiler is present, against expert.c. Runs on the CPU."""
import ctypes
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest

HERE = Path(__file__).resolve().parent
try:
    import torch
except ImportError:
    torch = None
if torch:
    names = dict(cpu=(), passes=('Folded',), common=('check',), long=('Long',))
    real = {n: sys.modules.get(n) for n in names}
    sys.modules.update({n: types.SimpleNamespace(**dict.fromkeys(x, object)) for n, x in names.items()})
    import device
    for n, module in real.items():
        sys.modules.pop(n) if module is None else sys.modules.update({n: module})
    FP8 = torch.arange(256, dtype=torch.uint8).view(torch.float8_e4m3fn).float()
    NIBBLE = torch.tensor([0, .5, 1, 1.5, 2, 3, 4, 6, 0, -.5, -1, -1.5, -2, -3, -4, -6])
EXPERTS, WIDE, HIDDEN, TOKENS = 20, 64, 32, 37  # the model has 128, 2304 and 1152


@unittest.skipUnless(torch, 'needs torch')
class Experts(unittest.TestCase):
    def setUp(self):
        self.make = torch.Generator().manual_seed(1)

    def bank(self, cols, four):
        def byte(*shape):
            return torch.randint(0, 256, shape, dtype=torch.uint8, generator=self.make)
        if four:
            return byte(EXPERTS, WIDE, cols // 2), byte(EXPERTS, WIDE, cols // 16) & 127 & ~64, torch.rand(EXPERTS, generator=self.make) + .1
        data = byte(EXPERTS, WIDE, cols)
        data[(data & 127) == 127] = 0  # not a number
        return data, 120 + byte(EXPERTS, WIDE, cols // 32) % 12, None

    def plain(self, data, scale, outer):
        """Each weight worked out from the tables in expert.c."""
        if outer is None:
            return FP8[data.long()] * (2. ** (scale.float() - 127)).repeat_interleave(32, 2)
        both = torch.stack([NIBBLE[(data & 15).long()], NIBBLE[(data >> 4).long()]], -1).flatten(2)
        return both * FP8[scale.long()].repeat_interleave(16, 2) * outer.view(-1, 1, 1)

    def test_every_four_bit_value_unpacks_exactly(self):
        data = torch.arange(256, dtype=torch.uint8).view(1, 8, 32)
        one = torch.full((1, 8, 4), 0x38, dtype=torch.uint8)
        self.assertEqual(float(FP8[0x38]), 1.)
        self.assertTrue(torch.equal(device.unpack(data, one, torch.ones(1)), self.plain(data, one, torch.ones(1))))

    def test_unpacked_weights_are_the_plain_ones(self):
        for four in (True, False):
            for cols in (WIDE, HIDDEN):
                bank = self.bank(cols, four)
                got, want = device.unpack(*bank), self.plain(*bank)
                self.assertEqual(got.shape, (EXPERTS, WIDE, cols))
                self.assertLessEqual(float(((got - want).abs() / want.abs().clamp(min=1e-30)).max()), 3e-7)

    def parts(self, four):
        up, down = self.bank(WIDE, four), self.bank(HIDDEN, four)
        x = torch.randn(TOKENS, WIDE, generator=self.make) / 9
        ids = torch.stack([torch.randperm(EXPERTS - 1, generator=self.make)[:8] for _ in range(TOKENS)])  # the last expert is never chosen
        ids[:, 0] = torch.where((ids[:, 1:] == 3).any(1), ids[:, 0], 3)  # one expert is chosen by every token
        return x, ids, torch.rand(TOKENS, 8, generator=self.make), up, down

    def test_a_mixture_is_the_sum_over_each_tokens_experts(self):
        for four in (True, False):
            x, ids, weight, up, down = self.parts(four)
            a, b = self.plain(*up), self.plain(*down)
            want = torch.zeros_like(x)
            for t in range(TOKENS):
                for k in range(8):
                    both = a[ids[t, k]] @ x[t]
                    g, u = both[::2], both[1::2]
                    want[t] += weight[t, k] * (b[ids[t, k]] @ (4 * (g / 4).tanh() * g.sigmoid() * 25 * (u / 25).tanh()))
            got = device.mixture(x, ids, weight, *(lambda e, m=m: device.unpack(m[0][e], m[1][e], None if m[2] is None else m[2][e]) for m in (up, down)))
            self.assertLess(float((got - want).abs().max() / want.abs().max()), 1e-5)

    @unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
    def test_it_agrees_with_the_code_that_every_cpu_result_used(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/'expert.so'
            subprocess.run(['cc', '-O2', '-fopenmp', '-shared', '-fPIC', str(HERE.parent/'inkling_cpu_v1/expert.c'), '-o', str(file), '-lm'], check=True)
            native = ctypes.CDLL(str(file)).expert
            native.argtypes, native.restype = [ctypes.c_void_p] * 7 + [ctypes.c_int] * 5, None
            for four in (True, False):
                x, ids, weight, up, down = self.parts(four)

                def mat(a, bank, first):
                    out, a, chosen = torch.empty(ids.numel(), WIDE), a.contiguous(), ids.contiguous()
                    native(*[q.data_ptr() for q in (out, a, chosen, bank[0], bank[1], FP8, FP8 if bank[2] is None else bank[2])], ids.numel(), a.shape[-1], WIDE, int(first), int(four))
                    return out
                both = mat(x, up, True)
                g, u = both[:, ::2], both[:, 1::2]
                want = (mat(4 * (g / 4).tanh() * g.sigmoid() * 25 * (u / 25).tanh(), down, False).view(TOKENS, 8, WIDE) * weight.unsqueeze(2)).sum(1)
                got = device.mixture(x, ids, weight, *(lambda e, m=m: device.unpack(m[0][e], m[1][e], None if m[2] is None else m[2][e]) for m in (up, down)))
                self.assertLess(float((got - want).abs().max() / want.abs().max()), 1e-5)

    def test_gradients_reach_the_input(self):
        x, ids, weight, up, down = self.parts(True)
        x.requires_grad_(True)
        banks = [lambda e, m=m: device.unpack(m[0][e], m[1][e], m[2][e]) for m in (up, down)]
        device.mixture(x, ids, weight, *banks).sum().backward()
        push = torch.randn(x.shape, generator=self.make) * 1e-3
        with torch.no_grad():
            change = (device.mixture(x + push, ids, weight, *banks) - device.mixture(x - push, ids, weight, *banks)).double().sum() / 2
        self.assertAlmostEqual(float((x.grad * push).double().sum() / change), 1, places=2)

    def test_a_check_can_see_and_replace_the_choice_of_experts(self):
        seen, score, theirs = [], torch.rand(3, 20, generator=self.make), torch.arange(8).expand(3, 8)
        best = score.sort(1, descending=True).indices[:, :8]
        reader = types.SimpleNamespace(visit=0, follow=None)
        self.assertTrue(torch.equal(device.Reader.choose(reader, score), best))
        reader.follow = lambda visit, own, given: seen.append((visit, torch.equal(own, best), given is score)) or theirs
        self.assertIs(device.Reader.choose(reader, score), theirs)
        self.assertEqual(seen, [(1, True, True)])


@unittest.skipUnless(torch, 'needs torch')
class Rule(unittest.TestCase):
    """device_check.py's rules on made-up readings of two visits, six hundred tokens and picks of eight."""

    @staticmethod
    def must(ok, why):
        if not ok:
            raise ValueError(why)

    def setUp(self):
        stubs = dict(adapter={}, cpu={}, passes=dict(Folded=type('Folded', (), dict(moe=lambda self, x, w, i: x))), long=dict(Long=object), quick=dict(LEVELS={}, pairs=None, prompt=None),
                     common=dict(check=self.must, sha=None, write=None), tokenizers=dict(Tokenizer=None))
        kept = {n: sys.modules.get(n) for n in stubs}
        sys.modules.update({n: types.SimpleNamespace(**x) for n, x in stubs.items()})
        try:
            import device_check
        finally:
            for n, module in kept.items():
                sys.modules.pop(n) if module is None else sys.modules.update({n: module})
        self.check = device_check
        self.one = dict(state=torch.zeros(600, 4), top=list(range(600)), second=list(range(1, 601)), lead=[1.] * 600, picks=torch.arange(8, dtype=torch.uint8).expand(2, 600, 8).clone(), margins=torch.full((2, 600), .1))
        self.own, self.loss = self.one['picks'].long(), torch.zeros(2, 600)

    def seen(self, h=None, got=None, own=None):
        return self.check.judge(self.one, self.one['state'] if h is None else h, got or self.one['top'], self.own if own is None else own, self.loss)

    def test_the_cpu_keeps_the_picks_that_the_gpu_reader_would_make(self):
        x = torch.randn(5, 16, generator=torch.Generator().manual_seed(1))
        w = {'mlp.gate.weight': torch.randn(32, 16, generator=torch.Generator().manual_seed(2)), 'mlp.gate.e_score_correction_bias': torch.zeros(32)}
        model = self.check.Kept()
        model.picks, model.margins = [], []
        self.assertIs(model.moe(x, w, 0), x)
        scores = torch.sigmoid(x @ w['mlp.gate.weight'].T)
        self.assertTrue(torch.equal(model.picks[0].long(), torch.argsort(scores, descending=True, stable=True)[:, :8]))
        best = scores.sort(descending=True).values
        self.assertTrue(torch.equal(model.margins[0], best[:, 7] - best[:, 8]))

    def test_the_same_reading_passes_in_any_order_of_picks(self):
        self.assertTrue(self.check.passed(self.seen(own=self.own.flip(2))))

    def test_one_far_token_or_many_slightly_far_ones_fail(self):
        for count, size in ((1, 2 * self.check.LIMIT), (12, 2 * self.check.NEARLY), (400, 2 * self.check.HALF)):
            h = self.one['state'].clone()
            h[:count] = size
            self.assertFalse(self.check.passed(self.seen(h=h)), (count, size))
        h = self.one['state'].clone()
        h[0] = .02  # as far as one token of a sound reader has been
        self.assertTrue(self.check.passed(self.seen(h=h)))

    def test_another_next_token_passes_only_as_the_other_half_of_a_near_tie_on_the_cpu(self):
        got = self.one['top'][:-1] + [self.one['second'][-1]]
        self.assertFalse(self.check.passed(self.seen(got=got)))
        self.one['lead'][-1] = self.check.NEAR / 2
        self.assertTrue(self.check.passed(self.seen(got=got)))
        self.assertFalse(self.check.passed(self.seen(got=got[:-1] + [7])))

    def test_the_two_best_tokens_and_the_lead(self):
        model = types.SimpleNamespace(head=torch.eye(4), top=lambda h: None)
        self.assertEqual(self.check.two(model, torch.tensor([[0., 3, 1, 0], [5, 0, 0, 4]])), dict(top=[1, 0], second=[2, 3], lead=[2., 1.]))

    def test_the_lanes_hold_three_of_the_cpus_prompts_and_end_past_the_window(self):
        plain = [[1, n] + [0] * (n - 2) for n in (200, 600, 400, 1061, 1062, 1070, 1088)]
        shown = [[2, n] + [0] * (n - 2) for n in (780, 800, 900, 1000, 1063, 1700)]
        asks, cuts = self.check.crossing(plain, shown)
        self.assertEqual(len(asks), self.check.LANES)
        self.assertTrue(all(p in asks for p in (plain[0], plain[-1], shown[0])))
        self.assertTrue(all(0 < c < len(p) for p, c in zip(asks, cuts)))

    def test_another_pick_passes_only_if_both_computers_nearly_tie(self):
        self.own[1, 2, 7] = 99
        self.assertFalse(self.check.passed(self.seen()))
        self.one['margins'][1, 2] = self.check.TIE / 2
        self.assertTrue(self.check.passed(self.seen()))
        self.loss[1, 2] = 2 * self.check.TIE
        self.assertFalse(self.check.passed(self.seen()))

    def test_the_lanes_fail_on_many_other_picks_too(self):
        seen = dict(gaps=[0.] * 12, by_cpu=[True] * 3 + [False] * 9, tokens_differ=0, share=0., widest=0.)
        self.assertTrue(self.check.level(seen))
        for change in (dict(share=2 * self.check.SHARE), dict(widest=self.check.TIE), dict(tokens_differ=1), dict(by_cpu=[False] * 12), dict(gaps=[0.] * 11 + [2 * self.check.BESIDE])):
            self.assertFalse(self.check.level({**seen, **change}), change)

    def test_many_other_picks_fail_even_at_ties(self):
        self.own[:, :9, 7], self.one['margins'][:] = 99, 0
        self.assertFalse(self.check.passed(self.seen()))

    def test_another_number_of_visits_is_an_error(self):
        with self.assertRaises(ValueError):
            self.seen(own=self.own[:1])


if __name__ == '__main__':
    unittest.main()
