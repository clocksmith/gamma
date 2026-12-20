"""Adds an attention-only PEFT adapter to the CPU engine's weights, whole or in part, and takes it out exactly."""
import json
import math
from pathlib import Path
import re

import torch

# PEFT name: (engine name, inputs, outputs)
SITES = {'wq_du': ('q_proj', 2304, 3072), 'wk_dv': ('k_proj', 2304, 1024),
         'wv_dv': ('v_proj', 2304, 1024), 'wo_ud': ('o_proj', 3072, 2304)}
NAME = re.compile(r'.*\blayers\.(\d+)\.(?:\w+\.)?(wq_du|wk_dv|wv_dv|wo_ud)\.lora_([AB])(?:\.default)?\.weight')
KINDS = {'BF16': torch.bfloat16, 'F32': torch.float32, 'F16': torch.float16}
OFF = ('rank_pattern', 'alpha_pattern', 'modules_to_save', 'lora_bias', 'use_dora', 'use_rslora', 'fan_in_fan_out',
       'exclude_modules', 'target_parameters', 'layers_to_transform')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def load(folder, rank, blocks=24):
    """Every pair as (A, B), keyed by block and site. Anything the engine would not apply is an error."""
    folder = Path(folder)
    config = json.loads((folder/'adapter_config.json').read_text())
    require(config['peft_type'] == 'LORA' and config['r'] == config['lora_alpha'] == rank and config.get('bias', 'none') == 'none'
            and not any(config.get(k) for k in OFF), 'adapter settings')
    raw = (folder/'adapter_model.safetensors').read_bytes()
    size = int.from_bytes(raw[:8], 'little')
    head = json.loads(raw[8:8 + size])
    head.pop('__metadata__', None)
    halves = {}
    for key, item in head.items():
        found = NAME.fullmatch(key)
        require(found, 'unexpected weight ' + key)
        block, site, half = int(found[1]), found[2], found[3]
        _, inputs, outputs = SITES[site]
        shape = (rank, inputs) if half == 'A' else (outputs, rank)
        start, end = item['data_offsets']
        kind = KINDS[item['dtype']]
        require(tuple(item['shape']) == shape and end - start == math.prod(shape) * kind.itemsize, 'shape ' + key)
        require((block, site, half) not in halves, 'repeated weight ' + key)
        data = torch.frombuffer(bytearray(raw[8 + size + start:8 + size + end]), dtype=kind).view(shape).float()
        require(bool(torch.isfinite(data).all()), 'nonfinite ' + key)
        halves[block, site, half] = data
    require(len(halves) == blocks * len(SITES) * 2 and {k[0] for k in halves} == set(range(blocks)), 'missing weights')
    return {(b, s): (halves[b, s, 'A'], halves[b, s, 'B']) for b, s, half in halves if half == 'A'}


class Installed:
    """`keep(block, site)` picks the part to add. Leaving the context puts the original tensors back, not a subtraction."""

    def __init__(self, layers, pairs, keep=lambda block, site: True):
        self.layers = layers
        self.pairs = {k: v for k, v in pairs.items() if keep(*k)}
        self.saved = {}

    def __enter__(self):
        for (block, site), (a, b) in self.pairs.items():
            key = f'self_attn.{SITES[site][0]}.linear.weight'
            stock = self.layers[block][key]
            require(stock.dtype == torch.float32 and stock.shape == (b.shape[0], a.shape[1]), f'engine weight {block} {site}')
            self.saved[block, key] = stock
            self.layers[block][key] = stock + b @ a
        return self

    def __exit__(self, *_):
        for (block, key), stock in self.saved.items():
            self.layers[block][key] = stock
        self.saved = {}
