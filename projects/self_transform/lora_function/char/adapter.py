"""Adds an attention adapter to the CPU engine's weights, whole or in part, and takes it out exactly.

swift/adapter.py with six matrix types, both PEFT naming styles and a scale of alpha / rank.
"""
import json
import math
from pathlib import Path
import re

import torch

# engine weight under self_attn: (short name in some files, inputs, outputs)
SITES = {'q_proj.linear': ('wq_du', 2304, 3072), 'k_proj.linear': ('wk_dv', 2304, 1024), 'v_proj.linear': ('wv_dv', 2304, 1024),
         'o_proj.linear': ('wo_ud', 3072, 2304), 'relative_position_bias.linear': ('wr_du', 2304, 384),
         'o_proj.gate_proj': ('gate_attn', 2304, 3072)}
SHORT = {v[0]: k for k, v in SITES.items()}
NAME = re.compile(r'(?:base_model\.model\.)?(?:model\.)?language_model\.layers\.(\d+)\.(?:attn|self_attn)\.([\w.]+)\.lora_([AB])\.weight')
KINDS = {'BF16': torch.bfloat16, 'F32': torch.float32}
OFF = ('rank_pattern', 'alpha_pattern', 'modules_to_save', 'lora_bias', 'use_dora', 'use_rslora', 'fan_in_fan_out',
       'exclude_modules', 'target_parameters', 'layers_to_transform', 'layer_replication')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def load(folder, sites, blocks=24):
    """Every pair as (A, scale * B), keyed by block and engine weight. Anything missing or unexpected is an error."""
    folder = Path(folder)
    config = json.loads((folder/'adapter_config.json').read_text())
    rank = config['r']
    require(config['peft_type'] == 'LORA' and config.get('bias', 'none') == 'none' and not any(config.get(k) for k in OFF), 'adapter settings')
    raw = (folder/'adapter_model.safetensors').read_bytes()
    size = int.from_bytes(raw[:8], 'little')
    head = json.loads(raw[8:8 + size])
    head.pop('__metadata__', None)
    halves = {}
    for key, item in head.items():
        found = NAME.fullmatch(key)
        site = found and SHORT.get(found[2], found[2])
        require(site in sites, 'unexpected weight ' + key)
        _, inputs, outputs = SITES[site]
        shape = (rank, inputs) if found[3] == 'A' else (outputs, rank)
        start, end = item['data_offsets']
        kind = KINDS[item['dtype']]
        require(tuple(item['shape']) == shape and end - start == math.prod(shape) * kind.itemsize, 'shape ' + key)
        at = int(found[1]), site, found[3]
        require(at not in halves, 'repeated weight ' + key)
        halves[at] = torch.frombuffer(bytearray(raw[8 + size + start:8 + size + end]), dtype=kind).view(shape).float()
        require(bool(torch.isfinite(halves[at]).all()), 'nonfinite ' + key)
    require(set(halves) == {(b, s, h) for b in range(blocks) for s in sites for h in 'AB'}, 'missing weights')
    return {(b, s): (halves[b, s, 'A'], halves[b, s, 'B'] * (config['lora_alpha'] / rank)) for b in range(blocks) for s in sites}


class Installed:
    """`keep(block, site)` picks the part to add. Leaving the context puts the original tensors back, not a subtraction."""

    def __init__(self, layers, pairs, keep=lambda block, site: True):
        self.layers = layers
        self.pairs = {k: v for k, v in pairs.items() if keep(*k)}
        self.saved = {}

    def __enter__(self):
        for (block, site), (a, b) in self.pairs.items():
            key = f'self_attn.{site}.weight'
            stock = self.layers[block][key]
            require(stock.dtype == torch.float32 and stock.shape == (b.shape[0], a.shape[1]), f'engine weight {block} {site}')
            self.saved[block, key] = stock
            self.layers[block][key] = stock + b @ a
        return self

    def __exit__(self, *_):
        for (block, key), stock in self.saved.items():
            self.layers[block][key] = stock
        self.saved = {}
