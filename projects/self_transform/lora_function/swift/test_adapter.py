import json
from pathlib import Path
import tempfile
import unittest

import torch

import adapter


def save(folder, pairs, rank, rename=lambda k: k, **config):
    head, body = {}, b''
    for (block, site), halves in pairs.items():
        for half, x in zip('AB', halves):
            data = bytes(x.bfloat16().view(torch.uint8).numpy())
            name = rename(f'base_model.model.language_model.layers.{block}.attn.{site}.lora_{half}.weight')
            head[name] = dict(dtype='BF16', shape=list(x.shape), data_offsets=[len(body), len(body) + len(data)])
            body += data
    raw = json.dumps(head).encode()
    (folder/'adapter_model.safetensors').write_bytes(len(raw).to_bytes(8, 'little') + raw + body)
    (folder/'adapter_config.json').write_text(json.dumps(dict(peft_type='LORA', r=rank, lora_alpha=rank, **config)))


class Adapter(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(1)
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.pairs = {(b, s): (torch.randn(2, i).bfloat16().float(), torch.randn(o, 2).bfloat16().float())
                      for b in range(2) for s, (_, i, o) in adapter.SITES.items()}
        self.layers = [{f'self_attn.{n}.linear.weight': torch.randn(o, i) for n, i, o in adapter.SITES.values()} for _ in range(2)]

    def test_reads_every_pair(self):
        save(self.folder, self.pairs, 2)
        got = adapter.load(self.folder, 2, blocks=2)
        self.assertEqual(got.keys(), self.pairs.keys())
        self.assertTrue(all(torch.equal(x, y) for k in got for x, y in zip(got[k], self.pairs[k])))

    def test_refuses_what_the_engine_would_not_apply(self):
        for change in (dict(rename=lambda k: k.replace('wq_du', 'wr_du')), dict(use_dora=True), dict(rank_pattern={'x': 4})):
            save(self.folder, self.pairs, 2, **change)
            with self.assertRaises(ValueError):
                adapter.load(self.folder, 2, blocks=2)
        save(self.folder, {k: v for k, v in self.pairs.items() if k != (1, 'wo_ud')}, 2)
        with self.assertRaises(ValueError):
            adapter.load(self.folder, 2, blocks=2)

    def test_adds_the_chosen_part_and_restores_the_same_tensors(self):
        stock = [dict(x) for x in self.layers]
        a, b = self.pairs[1, 'wo_ud']
        with adapter.Installed(self.layers, self.pairs, lambda block, site: block == 1 and site == 'wo_ud'):
            for block, layer in enumerate(self.layers):
                for key, x in layer.items():
                    if (block, key) == (1, 'self_attn.o_proj.linear.weight'):
                        self.assertTrue(torch.allclose(x, stock[1][key] + b @ a))
                    else:
                        self.assertIs(x, stock[block][key])
        self.assertTrue(all(x[k] is stock[i][k] for i, x in enumerate(self.layers) for k in x))


if __name__ == '__main__':
    unittest.main()
