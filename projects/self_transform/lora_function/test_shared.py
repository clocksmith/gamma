"""shared.py against generate.py with the real cache and a small random model: the same prompts must give the same answers and steps."""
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
    names = 'cpu', 'passes', 'think', 'inkling', 'common', 'generate', 'long', 'incremental', 'read_cases', 'shared', 'device'
    real, path = {n: sys.modules.pop(n, None) for n in names}, list(sys.path)
    sys.path[:0] = [str(HERE.parent/x) for x in ('wgsl', 'inkling_warp_v12/turns', 'inkling_warp_v14')]

    def refuse(ok, why):
        if not ok:
            raise ValueError(why)

    def note(file, row):
        with open(file, 'a') as f:
            f.write(json.dumps(row) + '\n')
    sys.modules.update(cpu=types.SimpleNamespace(t=torch), passes=types.SimpleNamespace(Folded=object, qualify=None), think=types.SimpleNamespace(**WORDS), inkling=types.SimpleNamespace(TOKENIZER=None, encode=lambda tok, row: (row,)),
                       common=types.SimpleNamespace(check=refuse, clock=lambda: 0, log=note, sha=None, write=None), read_cases=types.SimpleNamespace(need=refuse))
    import device
    import generate
    import shared
    for n in names:
        sys.modules.pop(n, None)
        if real[n]:
            sys.modules[n] = real[n]
    sys.path[:] = path
    SPECIAL = OPENER, END, REPLY, TEXT, STOP = 0, 1, 2, 3, 4


class Toy:
    """Six blocks of the real cache's attention and convolution with random weights. It is not a language model, only a reader with a memory."""

    def __init__(self, seed, words=24):
        make = torch.Generator().manual_seed(seed)

        def rand(*shape):
            return torch.randn(*shape, generator=make)
        self.embed, self.out, self.w = rand(words, 128), rand(128, words) + 0, rand(6, 128, 1, 4) / 4
        self.q, self.k, self.v, self.back = rand(6, 128, 3072) / 11, rand(6, 128, 1024) / 11, rand(6, 128, 1024) / 11, rand(6, 3072, 128) / 55
        self.proj, self.bias = rand(6, 16, 1024), rand(6, 128, 24 * 16) / 11
        self.out[:, [OPENER, END, STOP]] *= 1.3  # so that some prompts think and some answers end

    def read(self, ids, cache=None):
        if cache is None:
            cache = shared.Long(1, len(ids))
            cache.prefill(0, len(ids))
        h, n = self.embed[ids], len(ids)
        for b in range(6):
            h = cache.conv(h, self.w[b])
            thrice = [(h @ m[b]).view(n, 8, 128).repeat_interleave(3, 1) for m in (self.k, self.v)]
            h = torch.nn.functional.normalize(h + cache.mix((h @ self.q[b]).view(n, 24, 128), *thrice, (h @ self.bias[b]).view(n, 24, 16), self.proj[b], torch.zeros(n, 24)) @ self.back[b], dim=1) * 11
        return h

    passes, pinned = 3, read

    def top(self, h):
        return (h @ self.out).argmax(1).tolist()


class Tied(Toy):
    """A reader that also picks eight of ten experts. For the tied words, a whole reading and a copied one differ in the eighth by `apart`.
    Each token also gets `sure` picks without a tie."""

    def __init__(self, seed, apart, words, sure):
        super().__init__(seed)
        self.apart, self.words, self.sure, self.push = apart, torch.tensor(words), sure, torch.randn(10, 128, generator=torch.Generator().manual_seed(seed))

    def read(self, ids, cache=None):
        score = torch.arange(10, 0, -1.).repeat(len(ids), 1)
        score[:, 8] = score[:, 7] - 1
        score[torch.isin(torch.tensor(ids), self.words), 8] += 1 + (self.apart if ids[-1] == REPLY and len(ids) > 2 else -self.apart)
        for _ in range(self.sure):
            shared.cpu.t.argsort(torch.arange(10, 0, -1.).repeat(len(ids), 1), descending=True, stable=True)
        return super().read(ids, cache) + self.push[shared.cpu.t.argsort(score, descending=True, stable=True)[:, :8]].sum(1)


@unittest.skipUnless(torch, 'needs torch')
class Shared(unittest.TestCase):
    def prompts(self, seed):
        """Three openings of different lengths, five questions each, in mixed order."""
        make = torch.Generator().manual_seed(seed)

        def ids(n):
            return torch.randint(5, 24, (n,), generator=make).tolist()
        opens = [ids(n) for n in (9, 31, 2)]
        ready = [(f'q{n}', opens[n % 3] + ids(2 + n % 4) + [REPLY]) for n in range(15)]
        return ready, {i: n % 3 for n, (i, _) in enumerate(ready)}

    def both(self, seed):
        model, (ready, group) = Toy(seed), self.prompts(seed)
        out, tok = [], types.SimpleNamespace(decode=lambda ids, skip_special_tokens: ' '.join(map(str, ids)))
        generate.WINDOW, generate.ANSWER = 90, 9
        shelf = shared.Shelf(ready, group)
        for serve in (lambda b, o: generate.serve(model, tok, b, SPECIAL, o), lambda b, o: shared.serve(model, tok, b, shelf, SPECIAL, o)):
            with tempfile.TemporaryDirectory() as folder:
                records = [serve(ready[n:n + 12], Path(folder)) for n in (0, 12)]
                rows = [json.loads(x) for name in ('answers.jsonl', 'private.jsonl') for x in (Path(folder)/name).read_text().splitlines()]
                out.append(([r['steps'] for r in records], [{k: v for k, v in r.items() if k not in ('wall_ns', 'shared_tokens')} for r in rows]))
        return out, shelf

    def test_the_same_prompts_give_the_same_answers_thoughts_and_steps(self):
        thought = ended = 0
        with torch.inference_mode():
            for seed in range(12):
                (plain, copied), _ = self.both(seed)
                self.assertEqual(plain, copied)
                thought += sum(r['think']['started'] for r in plain[1][:15])
                ended += sum(r['ended'] for r in plain[1][:15])
        self.assertTrue(0 < thought < 180 and 0 < ended < 180, (thought, ended))  # both roads were taken

    def test_an_opening_is_read_again_only_when_a_batch_in_between_did_not_need_it(self):
        with torch.inference_mode():
            _, shelf = self.both(1)
        self.assertEqual(shelf.read_tokens, sum(shelf.cut.values()))
        self.assertTrue(all(shelf.cut[g] >= n for g, n in enumerate((9, 31, 2))))

    def test_the_check_before_a_run_sees_a_wrong_copy(self):
        ready, group = self.prompts(3)
        with torch.inference_mode():
            self.assertLess(shared.warm(Toy(3), shared.Shelf(ready, group), ready[:2]), 1e-2)
            shelf = shared.Shelf(ready, group)
            shelf.take(Toy(4), ready[:2])  # the opening as another model reads it
            with self.assertRaisesRegex(ValueError, 'shared parity'):
                shared.warm(Toy(3), shelf, ready[:2])

    def test_the_check_before_a_run_forgives_only_a_rare_pick_between_equal_experts(self):
        make = torch.Generator().manual_seed(9)
        ready = [(f'q{n}', torch.randint(5, 24, (size,), generator=make).tolist() + [REPLY]) for n, size in enumerate((1200, 1300))]
        longer = [(i + 'b', ids[:-2] + [ids[-2] % 19 + 5, REPLY]) for i, ids in ready]  # so that each group has two questions
        group = {i: int(i[1]) for i, _ in ready + longer}

        def warm(apart, sure):
            try:
                return shared.warm(Tied(9, apart, [REPLY], sure), shared.Shelf(ready + longer, group), ready)
            finally:
                self.assertIs(shared.cpu.t, torch)
        with torch.inference_mode():
            self.assertLess(warm(1e-6, 999), 1e-2)  # 2 ties in 4,000 picks after the copy
            for apart, sure in ((1e-2, 999), (1e-6, 99)):  # a wide lead, and 2 ties in 400 after the copy with none in 249,800 before it
                with self.assertRaisesRegex(ValueError, 'shared parity'):
                    warm(apart, sure)
            with mock.patch.object(shared.Picks, 'argsort', lambda self, score, **how: torch.argsort(score, **how)), mock.patch.object(shared, 'check', lambda ok, why: None):
                self.assertGreater(warm(1e-6, 0), 1)  # without the plain reading's experts, one such pick is a large gap

    def test_the_check_of_the_cache_forgives_only_a_rare_pick_between_equal_experts_too(self):
        make = torch.Generator().manual_seed(4)
        rows = [torch.randint(6, 24, (n,), generator=make).tolist() + [5] + torch.randint(6, 24, (6,), generator=make).tolist() + [REPLY] for n in (90, 110)]
        with torch.inference_mode():
            plain, tied = Toy(4), Tied(4, 1e-6, [5], 99)  # one tied word in each prompt, read before the last six
            tied.pinned = tied.read
            for model in (plain, tied):
                got = shared.qualify(model, None, rows)
                self.assertEqual((got['three_pass'], got['positions'], got['lanes']), (0., 6, 2))
                self.assertTrue(0 < got['cached'] < 1e-2)
            for change in (dict(apart=1e-2), dict(words=torch.tensor([REPLY])), dict(pinned=Toy(5).read), dict(passes=2)):  # a wide lead, 2 ties in 1,200 late picks, another reader, fewer passes
                model = Tied(4, 1e-6, [5], 99)
                model.pinned = model.read
                vars(model).update(change)
                with self.assertRaises(ValueError):
                    shared.qualify(model, None, rows)
                self.assertIs(shared.cpu.t, torch)
            real, wrong = shared.Cache.step, Toy(4)
            with mock.patch.object(shared.Cache, 'step', lambda self, live: (real(self, live), self.pos.sub_(1))), self.assertRaises(ValueError):  # one place too early
                shared.qualify(wrong, None, rows)

    def test_the_check_before_a_run_takes_the_shortest_and_the_longest_group(self):
        ready, group = self.prompts(5)
        self.assertEqual([group[i] for i, _ in shared.ends(ready, group)], [2, 1])
        self.assertEqual(shared.ends(ready[:1], group), ready[:1])
        with self.assertRaises(ValueError):
            shared.Shelf([('a', [5, 6]), ('b', [7, 6])], dict(a=0, b=0))

    def test_openings_on_both_sides_of_the_window_give_the_same_answers(self):
        """Most blocks see only the latest 1,024 positions."""
        model, make = Toy(7), torch.Generator().manual_seed(7)
        opens = [torch.randint(5, 24, (n,), generator=make).tolist() for n in (40, 1015, 1100)]
        ready = [(f'q{n}', opens[n % 3] + [5 + n, 6, REPLY]) for n in range(6)]
        with torch.inference_mode():
            self.assertLess(shared.warm(model, shared.Shelf(ready, {i: n % 3 for n, (i, _) in enumerate(ready)}), ready[:3]), 1e-2)

    def test_the_gpus_cache_reads_as_the_plain_one_for_any_number_of_lanes(self):
        model, make = Toy(8), torch.Generator().manual_seed(8)
        with torch.inference_mode():
            starts = [shared.Opening(model, torch.randint(5, 24, (n,), generator=make).tolist()) for n in (4, 1022, 9, 30)]
            few, many = shared.lanes(starts, 1040), device.Wide([starts[j % 4] for j in range(30)], 1040)
            taken = {s: (x.shape, x.data_ptr()) for s, x in many.kv.items()}
            self.assertEqual({shape for shape, _ in taken.values()}, {(2, 30, 8, 1040, 128)})
            for k in range(12):
                live = [j for j in range(30) if j % 4 != 2 or k < 5]  # one kind of lane stops early
                few.step([j for j in live if j < 4])
                many.step(live)
                want = model.read([5 + (k + j) % 19 for j in live if j < 4], few)
                got = model.read([5 + (k + j % 4) % 19 for j in live], many)
                place = {j: n for n, j in enumerate(j for j in live if j < 4)}
                self.assertLess(max(float((got[n] - want[place[j % 4]]).abs().max()) for n, j in enumerate(live)), 1e-4)
            self.assertEqual({s: (x.shape, x.data_ptr()) for s, x in many.kv.items()}, taken)  # nothing is taken later

    def test_the_shared_part_leaves_a_token_and_groups_stand_together(self):
        self.assertEqual([shared.common(x) for x in ([[5, 6, 7]], [[5, 6, 7], [5, 6, 7]], [[5, 6, 7], [5, 8, 7]], [[5, 6], [5, 6, 7]], [[5, 6], [7, 6]])], [2, 2, 1, 1, 0])
        rows = [dict(id=i, messages=[dict(role='user', content=c)]) for i, c in zip('abcd', ('T1 Q: x', 'T2 Q: y', 'T1 Q: z', 'T2 Q: Q: w'))]
        got, group = shared.grouped(rows, ' Q: ')
        self.assertEqual(([r['id'] for r in got], group), (list('acbd'), dict(a=0, b=1, c=0, d=2)))
        with self.assertRaises(ValueError):
            shared.grouped([*rows, dict(id='e', messages=[dict(role='user', content='none')])], ' Q: ')


if __name__ == '__main__':
    unittest.main()
