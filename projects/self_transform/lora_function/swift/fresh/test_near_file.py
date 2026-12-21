"""near_file.py on small made-up weights. Runs where ask.py's worker files are, with compact.py beside them."""
from pathlib import Path
import tempfile
import types
import unittest

import torch

import ask
import compact
import near_file


class NearFile(unittest.TestCase):
    def setUp(self):
        g = torch.Generator().manual_seed(5)
        sites = compact.SITES[:2]
        pairs = {(b, s): (torch.randn(4, 60, generator=g) * .01, torch.randn(40, 4, generator=g) * .02) for b in range(3) for s in sites}
        self.layers = [{f'self_attn.{s}.weight': (torch.randn(40, 60, generator=g) * .02).bfloat16().float() for s in sites} for _ in range(3)]
        self.before = [{k: v.clone() for k, v in x.items()} for x in self.layers]
        self.objects = [dict(x) for x in self.layers]
        self.folder = Path(tempfile.mkdtemp())
        (self.folder/'adapter_model.safetensors').write_bytes(compact.pack(pairs, 3000, 4)[0])

    def same(self):
        return all(torch.equal(x[k].view(torch.int32), y[k].view(torch.int32)) for x, y in zip(self.layers, self.before) for k in x)

    def test_load_reads_the_file_and_checks_its_sites(self):
        edit = near_file.load(self.folder, ask.SITES)
        self.assertEqual({s for _, s in edit}, set(compact.SITES[:2]))
        with self.assertRaises(ValueError):
            near_file.load(self.folder, ['v_proj.linear'])

    def test_ask_s_full_condition_writes_the_file_and_takes_it_out(self):
        near_file.patch()
        edit = ask.adapter.load(self.folder, ask.SITES)
        model = types.SimpleNamespace(layers=self.layers)
        with ask.condition(model, edit, '111'):
            self.assertFalse(self.same())
            self.assertTrue(all(x[k] is y[k] for x, y in zip(self.layers, self.objects) for k in x))
        self.assertTrue(self.same())

    def test_a_changed_bit_is_caught_on_the_way_out(self):
        edit = near_file.load(self.folder, ask.SITES)
        with self.assertRaises(RuntimeError):
            with near_file.Written(self.layers, edit):
                self.layers[0][f'self_attn.{compact.SITES[0]}.weight'][0, 0] += 2. ** -10


if __name__ == '__main__':
    unittest.main()
