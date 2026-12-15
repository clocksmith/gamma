"""Shared input checks for ST14. Nothing here downloads a model."""
import hashlib
import json
import os
from pathlib import Path
import sys
import numpy as np
import torch as t

HERE = Path(__file__).resolve().parent
V13 = HERE.parent / 'inkling_warp_v13'
MANIFEST = 'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
PY13 = 'ec1905d4b87c04c2c0a6c677c346f87bf727d53c40b29eecf03151c5e99bdbab'
C13 = 'e6d21946c6769a3f2d0e09534a425bb7358b16e9c65e263eb6f68a7242201039'
NAMES = ('self_attn.q_proj.linear.weight', 'self_attn.k_proj.linear.weight',
         'self_attn.v_proj.linear.weight', 'mlp.gate.weight')
SHAPES = ((3072, 2304), (1024, 2304), (1024, 2304), (128, 2304))


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def emit(**kw):
    print(json.dumps(kw, allow_nan=False, sort_keys=True), flush=True)


def raw(x):
    return memoryview(x.detach().numpy() if isinstance(x, t.Tensor) else x).cast('B')


def read_tensor(key):
    root = Path(os.environ['MODEL'])
    manifest = (root / 'manifest.json').read_bytes()
    check(sha(manifest) == MANIFEST, 'model identity')
    meta = json.loads(manifest)
    info = meta['tensors'][key]
    check(info['dtype'] == 'BF16', 'input dtype')
    buf = bytearray()
    for part in info.get('spans', [info]):
        sh = meta['shards'][part.get('shardIndex', part.get('shard'))]
        with (root / sh['filename']).open('rb') as f:
            f.seek(part['offset'])
            buf.extend(f.read(part['size']))
    check(len(buf) == info['size'], 'short shard')
    return t.frombuffer(buf, dtype=t.bfloat16).view(*info['shape']).float()


def runtime(label, data):
    import transformers
    check(t.get_num_threads() == 6, 'launch with OMP_NUM_THREADS=6 MKL_NUM_THREADS=6')
    print(f'[run-contract] run_name={label} pairs_input_spec={data} resume_from=none '
          f'resume_stage=none decode=greedy eval_dataset_paths={data} device=cpu '
          'schedule=mixed_from_start runtime_mode=cpu sweep_mode=live', file=sys.stderr, flush=True)
    emit(event='runtime', torch=t.__version__, transformers=transformers.__version__,
         cuda=t.cuda.is_available(), devices=t.cuda.device_count(), device='cpu',
         threads=t.get_num_threads(), manifest=MANIFEST)


check(sha((V13 / 'st13_bhl_adapters.py').read_bytes()) == PY13, 'changed ST13 adapter')
check(sha((V13 / 'bhl.c').read_bytes()) == C13, 'changed ST13 kernel')
sys.path.insert(0, str(V13))
import st13_bhl_adapters as base
