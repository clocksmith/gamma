"""No weights and no model output. A stand-in block checks the pass loop against the pinned one."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
WIDTH = 2304


def block(self, i, h, states, msg):
    import torch
    self.calls.append((i, msg is not None, len(states)))
    if i % 6 == 0:
        states.append(h)
    out = torch.tanh(h * (1 + i / 50) + .01 * len(states)) + torch.roll(h, i + 1, -1) * .1
    return out if msg is None else out + sum(k * m for k, m in zip((.1, .2, .3, .4), msg))


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler for a stand-in expert library')
class Loop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The pinned reader loads ./expert.so when imported. Give it an empty one in a scratch folder.
        cls.old, cls.tmp = os.getcwd(), tempfile.TemporaryDirectory()
        os.chdir(cls.tmp.name)
        Path('stub.c').write_text('void expert(void){}\n')
        subprocess.run(['cc', '-shared', '-o', 'expert.so', 'stub.c'], check=True)
        sys.path[:0] = [str(HERE), str(HERE.parent/'inkling_cpu_v1'), str(HERE.parent/'inkling_warp_v12/turns')]
        import torch
        import cpu
        import passes
        cpu.guard = lambda gib: None
        torch.manual_seed(0)
        cls.torch, cls.cpu, cls.passes = torch, cpu, passes
        cls.d = {'model.embed_tokens.weight': torch.randn(50, WIDTH),
                 'model.embed_tokens.embed_norm.weight': torch.rand(WIDTH) + .5,
                 'model.message_input.qm_query': torch.randn(12 * 2 * WIDTH),
                 'model.message_input.kv_query': torch.randn(12 * 2 * WIDTH),
                 'model.final_input.query': torch.randn(2, WIDTH), 'model.norm.weight': torch.rand(WIDTH) + .5}

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.old)
        cls.tmp.cleanup()

    def run_loop(self, base, count=None):
        stub = type('Stub', (base,), dict(block=block))
        model = stub.__new__(stub)
        model.d, model.calls = self.d, []
        if count:
            model.passes = count
        return model, model.hidden([3, 7, 11, 2, 40])

    def test_three_passes_are_the_pinned_loop(self):
        pinned, want = self.run_loop(self.cpu.Model)
        folded, got = self.run_loop(self.passes.Folded, 3)
        self.assertTrue(self.torch.equal(got, want))
        self.assertEqual(folded.calls, pinned.calls)
        self.assertEqual(len(pinned.calls), 48)

    def test_other_counts(self):
        pinned, want = self.run_loop(self.cpu.Model)
        for count in (1, 2, 4, 6):
            model, out = self.run_loop(self.passes.Folded, count)
            self.assertEqual(len(model.calls), 12 + 12 * count)
            self.assertFalse(self.torch.equal(out, want))
            # Only the first pass runs without messages, and the six closing blocks always run last.
            self.assertEqual([c[1] for c in model.calls[6:]], [False] * 12 + [True] * (12 * count - 12) + [False] * 6)
            self.assertEqual([c[0] for c in model.calls[-6:]], list(range(18, 24)))
        two, _ = self.run_loop(self.passes.Folded, 2)
        self.assertEqual(two.calls[:30], pinned.calls[:30])


if __name__ == '__main__':
    unittest.main()
