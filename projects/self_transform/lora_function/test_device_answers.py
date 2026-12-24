"""device_answers.py's rules on a small random reader that picks experts, and shared.py's two ways of watching those picks. No real model runs."""
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
try:
    import torch
except ImportError:
    torch = None
if torch:
    WORDS = dict(THINK='<|content_thinking|>', END='<|end_message|>', MODEL='<|message_model|>', TEXT='<|content_text|>')

    def refuse(ok, why):
        if not ok:
            raise ValueError(why)

    def note(file, row):
        with open(file, 'a') as f:
            f.write(json.dumps(row) + '\n')
    stubs = dict(cpu=types.SimpleNamespace(t=torch, PIN='p'), passes=types.SimpleNamespace(Folded=object, qualify=None), think=types.SimpleNamespace(**WORDS), inkling=types.SimpleNamespace(TOKENIZER=None, encode=lambda tok, row: (row,)),
                 common=types.SimpleNamespace(check=refuse, clock=lambda: 0, log=note, sha=None, write=None), read_cases=types.SimpleNamespace(need=refuse), tokenizers=types.SimpleNamespace(Tokenizer=None),
                 cost=types.SimpleNamespace(marks=None, rotation=None), adapter=types.SimpleNamespace(SITES={}, SHORT={}, KINDS={}, OFF=()))
    names = *stubs, 'generate', 'long', 'incremental', 'shared', 'device', 'device_check', 'quick', 'device_answers'
    real, path = {n: sys.modules.pop(n, None) for n in names}, list(sys.path)
    sys.path[:0] = [str(HERE), *(str(HERE.parent/x) for x in ('wgsl', 'inkling_warp_v12/turns'))]
    sys.modules.update(stubs)
    import device
    import bits
    import device_answers as answers
    import generate
    import shared
    for n in names:
        sys.modules.pop(n, None)
        if real[n]:
            sys.modules[n] = real[n]
    sys.path[:] = path
    SPECIAL = 0, 1, 2, 3, 4


class Toy:
    """Six blocks of the real cache's attention and convolution, each with a choice of 8 out of 16 experts by way of cpu.py's torch.

    `noise` moves every score a little, as another computer's rounding would. At word 9 the eighth and ninth expert score alike.
    """

    def __init__(self, seed, noise=0., words=24):
        make = torch.Generator().manual_seed(seed)

        def rand(*shape):
            return torch.randn(*shape, generator=make)
        self.embed, self.head, self.w, self.noise = rand(words, 128), rand(words, 128), rand(6, 128, 1, 4) / 4, noise
        self.q, self.k, self.v, self.back = rand(6, 128, 3072) / 11, rand(6, 128, 1024) / 11, rand(6, 128, 1024) / 11, rand(6, 3072, 128) / 55
        self.proj, self.bias, self.gate, self.push = rand(6, 16, 1024), rand(6, 128, 24 * 16) / 11, rand(6, 128, 16) / 40, rand(6, 16, 128) * 2
        self.head[[0, 1, 4]] *= 1.2

    def choose(self, score):
        return shared.cpu.t.argsort(score, descending=True, stable=True)[:, :8]

    def read(self, ids, cache):
        h, n = self.embed[ids], len(ids)
        for b in range(6):
            h = cache.conv(h, self.w[b])
            thrice = [(h @ m[b]).view(n, 8, 128).repeat_interleave(3, 1) for m in (self.k, self.v)]
            h = torch.nn.functional.normalize(h + cache.mix((h @ self.q[b]).view(n, 24, 128), *thrice, (h @ self.bias[b]).view(n, 24, 16), self.proj[b], torch.zeros(n, 24)) @ self.back[b], dim=1) * 11
            score = (h @ self.gate[b]).sigmoid()
            if b == 2:
                tied = (torch.tensor(ids) == 9).nonzero().view(-1)
                best = score[tied].sort(1, descending=True)
                score[tied[:, None], best.indices[:, 8:9]] = best.values[:, 7:8] + self.noise
            h = h + self.push[b][self.choose(score)].sum(1)
        return h

    def top(self, h):
        return (h @ self.head.T).argmax(1).tolist()


class Hooked(Toy):
    """The same reader with the hook of device.Reader instead."""
    visit, follow, choose = 0, None, device.Reader.choose if torch else None

    def read(self, ids, cache):
        self.visit = 0
        return super().read(ids, cache)


class Crossed(Toy):
    """After eight steps the first lane holds the second lane's cache."""
    steps = 0

    def read(self, ids, cache):
        self.steps += cache.select is None
        if self.steps == 8 and cache.select is None:
            for x in cache.kv.values():
                x[:, 0] = x[:, 1]
        return super().read(ids, cache)


@unittest.skipUnless(torch, 'needs torch')
class Rules(unittest.TestCase):
    def setUp(self):
        make = torch.Generator().manual_seed(4)

        def ids(n):
            return torch.randint(5, 24, (n,), generator=make).tolist()
        opens = [ids(n) for n in (9, 31, 20)]
        self.ready = sorted(((f'q{n}', opens[n % 3] + ids(3 + n % 4) + [2]) for n in range(9)), key=lambda x: int(x[0][1]) % 3)
        self.group = {i: int(i[1]) % 3 for i, _ in self.ready}
        generate.WINDOW, generate.ANSWER = 130, 40
        for patch in (mock.patch.object(answers, 'two', self.two), mock.patch.dict(sys.modules, device=device), torch.inference_mode()):
            patch.__enter__()
            self.addCleanup(patch.__exit__, None, None, None)

    @staticmethod
    def two(model, h):
        best = (h @ model.head.T).topk(2, dim=1)
        return dict(top=best.indices[:, 0].tolist(), second=best.indices[:, 1].tolist(), lead=(best.values[:, 0] - best.values[:, 1]).tolist())

    def shelf(self):
        shelf = shared.Shelf(self.ready, self.group)
        shelf.where = 'cpu'
        return shelf

    def tape(self, model, lanes=9, other=None):
        with tempfile.TemporaryDirectory() as folder:
            tape = answers.Tape(model, self.shelf(), other)
            return tape.serve(types.SimpleNamespace(decode=lambda ids, skip_special_tokens: ' '.join(map(str, ids))), self.ready, lanes, SPECIAL, Path(folder)), answers.records(Path(folder))

    def held(self, one, got):
        return [answers.held(one[i], got[i])['ok'] for i, _ in self.ready]

    def test_a_tape_does_not_change_what_is_written_and_holds_every_token(self):
        tape, rows = self.tape(Toy(1))
        with tempfile.TemporaryDirectory() as folder:
            shared.serve(Toy(1), types.SimpleNamespace(decode=lambda ids, skip_special_tokens: ' '.join(map(str, ids))), self.ready, self.shelf(), SPECIAL, Path(folder))
            self.assertEqual(answers.records(Path(folder)), rows)
        for (i, ids), row in zip(self.ready, rows):
            self.assertEqual(tape[i]['ids'][:len(ids)], ids)
            self.assertEqual(len(tape[i]['ids']), row['prompt_tokens'] + row['steps'])
            self.assertEqual(tape[i]['picks'].shape, (6, len(tape[i]['ids']), 8))
            text = [int(x) for x in row['answer'].split()]
            self.assertTrue(any(tape[i]['ids'][k:k + len(text)] == text for k in range(len(ids), len(tape[i]['ids']) + 1)))

    def test_both_hooks_give_the_same_tape(self):
        (one, rows), (two, others) = self.tape(Toy(1)), self.tape(Hooked(1))
        self.assertEqual(rows, others)
        for i in one:
            self.assertTrue(torch.equal(one[i]['picks'], two[i]['picks']))
            self.assertIs(shared.cpu.t, torch)

    def test_the_checks_before_a_run_judge_by_either_hook(self):
        rows = [[*ids[:-1], 5, 6, 7, 8, 10, 2] for _, ids in self.ready[::4]]  # word 9 only before the last six
        for reader, pinned in ((Toy, None), (Hooked, 'no pinned reader')):
            for noise, extra, ok in ((1e-6, 0, True), (1e-6, 9, False)):
                class One(reader):
                    passes, lone = 3, 0

                    def read(self, ids, cache=None):
                        if cache is None:
                            cache = shared.Long(1, len(ids))
                            cache.prefill(0, len(ids))
                        self.noise = noise if len(ids) > 2 else -noise
                        return super().read([extra or x if n == len(ids) - 1 and len(ids) < 3 else x for n, x in enumerate(ids)], cache)

                    def pinned(self, ids):
                        if pinned:
                            raise RuntimeError(pinned)
                        return self.read(ids)
                with self.subTest(reader=reader.__name__, ok=ok), mock.patch.object(shared, 'SHARE', 1.):
                    if ok:
                        self.assertEqual(shared.qualify(One(1), None, rows)['three_pass'], None if pinned else 0.)
                        self.assertLess(shared.warm(One(1), self.shelf(), self.ready[::4]), 1e-2)
                    else:  # another word than the whole reading had
                        with self.assertRaisesRegex(ValueError, 'cached parity'):
                            shared.qualify(One(1), None, rows)
                    self.assertIs(shared.cpu.t, torch)

    def test_a_tie_that_rounding_decides_is_the_cause_and_the_held_run_passes(self):
        caused = 0
        for seed in range(1, 6):
            one, got = self.tape(Toy(seed, -1e-6))[0], self.tape(Hooked(seed, 1e-6))[0]
            traces = {i: answers.trace(one[i], got[i]) for i in one}
            self.assertTrue(all(x['ok'] for x in traces.values()), traces)
            caused += sum(x['cause'] == 'experts' for x in traces.values())
            with mock.patch.dict(answers.passed.__globals__, SHARE=1.):  # these ties are common
                self.assertTrue(all(self.held(one, self.tape(Hooked(seed, 1e-6), other=one)[0])))
        self.assertGreater(caused, 3)

    def test_a_wide_pick_a_wrong_token_and_another_model_are_not_excused(self):
        one = self.tape(Toy(2, -1e-6))[0]
        wide = self.tape(Hooked(2, 1e-2))[0]
        found = [answers.trace(one[i], wide[i]) for i in one if 9 in one[i]['ids']]
        self.assertTrue(found and not any(x['ok'] for x in found))
        self.assertFalse(any(self.held(one, self.tape(Hooked(3), other=one)[0])))
        long = max(one.values(), key=lambda x: len(x['ids']) - x['asked'])
        same = dict(long)
        at = next(k for k in range(same['asked'] + 2, len(same['ids']) - 1) if same['lead'][k] >= answers.NEAR)
        same['ids'], same['top'] = list(same['ids']), list(same['top'])
        same['top'][at] = same['ids'][at + 1] = same['second'][at]
        seen = answers.trace(long, same)
        self.assertEqual((seen['ok'], seen['cause'], seen['first_other_token']), (False, 'NONE', at + 1 - same['asked']))
        near = {**long, 'lead': [0.] * len(long['lead'])}
        self.assertEqual((answers.trace(near, same)['ok'], answers.trace(near, same)['cause']), (True, 'tokens'))

    def test_the_held_run_names_the_lane_with_anothers_cache(self):
        one = self.tape(Toy(1))[0]
        self.assertEqual(self.held(one, self.tape(Toy(1), other=one)[0]), [True] * 9)
        self.assertEqual(self.held(one, self.tape(Crossed(1), other=one)[0]), [False] + [True] * 8)

    def test_the_same_tapes_are_told_from_tapes_with_one_other_bit(self):
        one, two = ({4: self.tape(Toy(1))[0]} for _ in range(2))
        self.assertEqual(bits.apart(one, two), [])
        rid = self.ready[3][0]
        two[4][rid]['state'][2, 1] = torch.nextafter(two[4][rid]['state'][2, 1], torch.tensor(9.))
        self.assertEqual([x.split(' by')[0] for x in bits.apart(one, two)], [f'/4/{rid}/state'])

    def test_an_opening_of_another_group_or_of_other_weights_is_named(self):
        one = self.tape(Toy(1))[0]
        shelf = self.shelf()
        other = shared.Opening(Toy(1), self.ready[-1][1][:shelf.cut[0]])
        with answers.handed(lambda own, batch: [other, *own[1:]]):
            self.assertEqual(self.held(one, self.tape(Hooked(1), other=one)[0]), [False] + [True] * 8)
        wrong = {g: shared.Opening(Toy(2), ids[:shelf.cut[g]]) for g, ids in {self.group[i]: ids for i, ids in self.ready}.items()}
        with answers.handed(lambda own, batch: [wrong[self.group[i]] for i, _ in batch]):
            self.assertEqual(self.held(one, self.tape(Hooked(1), other=one)[0]), [False] * 9)

    def test_an_opening_that_is_dropped_after_every_batch_and_read_again_changes_no_answer(self):
        def run(drop):
            shelf = self.shelf()
            with tempfile.TemporaryDirectory() as folder:
                for n in range(0, 9, 4):
                    shared.serve(Hooked(1), types.SimpleNamespace(decode=lambda ids, skip_special_tokens: ' '.join(map(str, ids))), self.ready[n:n + 4], shelf, SPECIAL, Path(folder))
                    shelf.kept.clear() if drop else None
                return answers.records(Path(folder)), shelf.read_tokens
        (kept, once), (dropped, more) = run(False), run(True)
        self.assertEqual(kept, dropped)
        self.assertGreater(more, once)

    def test_a_text_that_differs_only_in_its_last_token_is_read_back(self):
        one = self.tape(Toy(1))[0]
        got = {i: answers.upto(x, len(x['ids'])) for i, x in one.items()}
        self.assertEqual(answers.unread(one, {4: got, 1: got}), [])
        i = self.ready[3][0]
        got[i]['top'][-1] = got[i]['second'][-1]
        self.assertEqual(got[i]['ids'], one[i]['ids'])
        self.assertEqual(answers.unread(one, {4: got, 1: got}), [(4, i)])

    def test_only_the_cpus_own_lead_excuses_a_token_that_the_cpu_does_not_choose(self):
        one = max(self.tape(Toy(1))[0].values(), key=lambda x: len(x['ids']))
        own = {k: one[k] for k in ('top', 'second', 'lead')}
        self.assertTrue(answers.chosen(one, own, one)['ok'])
        text = answers.upto(one, len(one['ids']))
        text['top'][-1] = text['second'][-1]
        for gpu, mine, ok in ((0., 1., False), (1., 0., True)):
            text['lead'][-1] = gpu
            self.assertEqual(answers.chosen(text, own | dict(lead=[*own['lead'][:-1], mine]), one)['ok'], ok)

    def test_the_lanes_do_not_change_the_answers(self):
        one = self.tape(Toy(1), 1)[0]
        for lanes in (4, 9):
            got = self.tape(Toy(1), lanes)[0]
            self.assertTrue(all(answers.trace(one[i], got[i])['ok'] for i in one))

    def test_a_root_is_a_pick_that_no_earlier_one_can_have_changed(self):
        other = torch.zeros(4, 5, dtype=torch.bool)
        for v, t in ((2, 1), (3, 1), (3, 4), (1, 3), (2, 0)):
            other[v, t] = True
        self.assertEqual(answers.roots(other).nonzero().tolist(), [[1, 3], [2, 0], [2, 1]])

    def test_how_far_behind_the_given_picks_score(self):
        score = torch.arange(12, 0, -1.).view(1, 1, 12) / 10
        one = dict(rank=torch.arange(12).view(1, 1, 12), score=score)
        for last, want in ((7, 0.), (8, .1), (10, .3), (50, answers.WIDE)):
            self.assertAlmostEqual(float(answers.behind(one, torch.tensor([[[0, 1, 2, 3, 4, 5, 6, last]]]))), want, places=5)


if __name__ == '__main__':
    unittest.main()
