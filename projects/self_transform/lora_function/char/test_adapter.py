import json
from pathlib import Path
import tempfile
import unittest

import torch

import adapter

LONG = {'base_model.model.model.language_model.layers.{}.self_attn.{}': lambda s: s,
        'language_model.layers.{}.attn.{}': lambda s: adapter.SITES[s][0]}


def save(folder, pairs, style, rank=2, alpha=4, **config):
    head, body = {}, b''
    for (block, site), halves in pairs.items():
        for half, x in zip('AB', halves):
            data = bytes(x.contiguous().view(torch.uint8).numpy())
            name = style.format(block, LONG[style](site)) + f'.lora_{half}.weight'
            head[name] = dict(dtype='F32', shape=list(x.shape), data_offsets=[len(body), len(body) + len(data)])
            body += data
    raw = json.dumps(head).encode()
    (folder/'adapter_model.safetensors').write_bytes(len(raw).to_bytes(8, 'little') + raw + body)
    (folder/'adapter_config.json').write_text(json.dumps(dict(peft_type='LORA', r=rank, lora_alpha=alpha, **config)))


class Adapter(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(1)
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.pairs = {(b, s): (torch.randn(2, i), torch.randn(o, 2)) for b in range(2) for s, (_, i, o) in adapter.SITES.items()}
        self.layers = [{f'self_attn.{s}.weight': torch.randn(o, i) for s, (_, i, o) in adapter.SITES.items()} for _ in range(2)]

    def test_reads_both_naming_styles_and_applies_the_scale(self):
        for style in LONG:
            save(self.folder, self.pairs, style)
            got = adapter.load(self.folder, adapter.SITES, blocks=2)
            self.assertEqual(got.keys(), self.pairs.keys())
            for k, (a, b) in got.items():
                self.assertTrue(torch.equal(a, self.pairs[k][0]) and torch.equal(b, 2 * self.pairs[k][1]))

    def test_refuses_missing_extra_and_unsupported(self):
        style = next(iter(LONG))
        save(self.folder, self.pairs, style)
        with self.assertRaises(ValueError):
            adapter.load(self.folder, [s for s in adapter.SITES if s != 'o_proj.gate_proj'], blocks=2)
        save(self.folder, {k: v for k, v in self.pairs.items() if k != (1, 'q_proj.linear')}, style)
        with self.assertRaises(ValueError):
            adapter.load(self.folder, adapter.SITES, blocks=2)
        save(self.folder, self.pairs, style, use_dora=True)
        with self.assertRaises(ValueError):
            adapter.load(self.folder, adapter.SITES, blocks=2)

    def test_adds_the_chosen_part_and_restores_the_same_tensors(self):
        stock = [dict(x) for x in self.layers]
        a, b = self.pairs[1, 'o_proj.gate_proj']
        with adapter.Installed(self.layers, self.pairs, lambda block, site: block == 1 and site == 'o_proj.gate_proj'):
            for block, layer in enumerate(self.layers):
                for key, x in layer.items():
                    if (block, key) == (1, 'self_attn.o_proj.gate_proj.weight'):
                        self.assertTrue(torch.allclose(x, stock[1][key] + b @ a))
                    else:
                        self.assertIs(x, stock[block][key])
        self.assertTrue(all(x[k] is stock[i][k] for i, x in enumerate(self.layers) for k in x))


if __name__ == '__main__':
    unittest.main()
