"""Private inputs only: save the two-question mean disagreement, never activations."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
from zipfile import ZipFile
import json
import sys

import numpy as np

from replay import checked, pack, require


def project(samples, head):
    start = perf_counter_ns()
    with ZipFile(checked('resident/direct-history.zip')) as z:
        events = z.read('events.jsonl')
        checks = z.read('checks.sha256').decode().splitlines()
    raw = samples.read_bytes()
    weights = head.read_bytes()
    for name, data in [('events.jsonl', events), ('samples.f32', raw)]:
        require(sha256(data).hexdigest() + '  ' + name in checks, name)
    require(sha256(weights).hexdigest() ==
            '38afa231a4b28ac07e0942c6c9b51da12ad6178cad83a9226ec7b7f720cdf593', 'head')
    obs = [x for x in map(json.loads, events.splitlines()) if x['event'] == 'predicted']
    data = np.frombuffer(raw, '<f4').reshape(500, 2, 6, 2304)
    for i, (x, row) in enumerate(zip(obs, data, strict=True)):
        require(sha256(row).hexdigest() == x['tag'] and x['offset'] == i * row.nbytes,
                'row mismatch')
        require((x['i'], x['repeat']) == (i if i < 480 else i - 160, i >= 480), 'sequence')
    verify = perf_counter_ns()
    mat = (np.frombuffer(weights, '<u2').astype('<u4') << 16).view('<f4').reshape(3, 2304)
    scale, no, yes = mat.astype('float64')
    # Stored in visit order 6, 18, 30, 42, 48, final. Check only the final readout.
    x = data[:, :, [1, 2, 3, 5], :].astype('float64')
    h = x * scale / np.sqrt(np.mean(x * x, axis=-1, keepdims=True) + 1e-6)
    logits = 30 * np.tanh(h @ np.stack([no, yes], axis=1) / 30)
    original = np.array([[f['scores'] for f in row['fields']] for row in obs])
    delta = float(abs(logits[:, :, 3] - original).max())
    require(delta < .002 and np.array_equal(original.argmax(-1), logits[:, :, 3].argmax(-1)),
            'projection parity')
    p = np.exp(logits[:, :, :3])
    p /= p.sum(axis=-1, keepdims=True)
    kl = (p * np.log(p / p.mean(axis=2, keepdims=True))).sum(axis=-1)
    values = kl.mean(axis=(1, 2))
    require(np.allclose(values[480:], values[320:340], rtol=0, atol=1e-12), 'repeat')
    output = dict(samples_sha256=sha256(raw).hexdigest(), head_sha256=sha256(weights).hexdigest(),
                  rows=len(obs), max_error=round(delta, 10), js=[round(v, 12) for v in values[:480].tolist()])
    print('Verified projections:', len(obs)*2, 'maximum logit error', delta)
    print('numpy', np.__version__, 'load/check ns', verify-start,
          'project and validate ns', perf_counter_ns()-verify)
    return output


if __name__ == '__main__':
    samples, head, dest = map(Path, sys.argv[1:])
    result = project(samples, head)
    with dest.open('xb') as f:
        f.write(pack(result))
