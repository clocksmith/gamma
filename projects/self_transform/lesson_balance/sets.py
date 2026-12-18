"""Enumerate the frozen medium reader on subsets using centered Gram matrices."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
from time import monotonic_ns
from zipfile import ZipFile
import zlib

import numpy as np


HERE = Path(__file__).resolve().parent
V16 = '../inkling_warp_v16/'
PINS = {path: h for h, path in (line.split() for line in (HERE/'INPUTS.sha256').read_text().splitlines())}
N = 1 << 16
MASKS = np.arange(N, dtype='<u2')
BITS = (MASKS[:, None] >> np.arange(16, dtype=np.uint16)) & 1
INDEX = [np.flatnonzero(BITS.sum(1) == k) for k in range(17)]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path):
    b = (HERE/path).read_bytes()
    require(sha256(b).hexdigest() == PINS[path], 'modified '+path)
    return b


def subset_gaps(gram, train, labels, later, chosen):
    # X has one unit vector per lesson and evaluation query. Center on the retained
    # lessons only. Subtracting the full-file mean would leak the removed lessons.
    k = chosen.shape[1]
    g = gram[chosen[:, :, None], chosen[:, None, :]]
    m = g.mean(axis=2)
    avg = m.mean(axis=1)[:, None, None]
    z = g - m[:, :, None] - m[:, None, :] + avg
    scale = np.maximum(.015, np.trace(z, axis1=1, axis2=2)/k)[:, None, None]
    p = train[chosen]
    kernel = 1 + p[:, :, None]*p[:, None, :] + z/scale + 2*np.eye(k)
    alpha = np.linalg.solve(kernel, (labels[chosen]-p)[:, :, None])
    b = gram[chosen, 16:]
    cross = b - m[:, :, None] - b.mean(axis=1, keepdims=True) + avg
    query = 1 + p[:, :, None]*later + cross/scale
    return later + (alpha*query).sum(axis=1)


def enumerate_field(x, train, labels, later):
    require(x.shape[0] == 24 and np.isfinite(x).all(), 'field geometry')
    gram = x @ x.T
    out = np.zeros(N, dtype=np.uint16)
    result = np.zeros((N, 8))
    result[0] = later
    for k, indices in enumerate(INDEX[1:], 1):
        for i in range(0, len(indices), 1024):
            ids = indices[i:i+1024]
            chosen = np.nonzero(BITS[ids])[1].reshape(len(ids), k)
            result[ids] = subset_gaps(gram, train, labels, later, chosen)
    require(np.isfinite(result).all(), 'nonfinite projection')
    for j in range(8):
        out |= (result[:, j] > 0).astype(np.uint16) << j
    return out, float(abs(result).min())


def load(folder):
    for name in ('chronology.py', 'verify.py', 'replicate.py'):
        pinned(V16+name)
    sys.path.insert(0, str(HERE/V16))
    import replicate as reader
    arc = 'receipts/queues/plain.zip'
    pinned(V16+arc)
    src = json.loads(pinned(V16+'receipts/queues/plain.json'))
    old = json.loads(pinned('../lesson_removal/predictions.json'))['records']
    with ZipFile(HERE/V16/arc) as z:
        pins = {n: h for h, n in (line.split() for line in z.read('stream/checks.sha256').decode().splitlines())}
        events = z.read('stream/events.jsonl')
    raw = (folder/'samples.f32').read_bytes()
    require(sha256(raw).hexdigest() == pins['samples.f32'] and
            sha256(events).hexdigest() == pins['events.jsonl'], 'recording')
    obs = [v for v in map(json.loads, events.splitlines()) if v['event'] == 'predicted']
    samples = np.frombuffer(raw, '<f4').reshape(500, 2, 6, 2304)
    for i, (q, s) in enumerate(zip(obs, samples, strict=True)):
        require(sha256(s.tobytes()).hexdigest() == q['tag'] and q['offset'] == i*s.nbytes,
                'sample alignment')
    features = np.stack([reader.coded(reader.vectors(s), 'medium') for s in samples[:480]])
    gaps = np.array([[u['scores'][1]-u['scores'][0] for u in q['fields']] for q in obs[:480]])
    tasks = {}
    for job, record in old.items():
        earlier, later = record['teaching'], record['later']
        require(all(obs[i]['job'] == job and obs[i]['i'] == i for i in earlier+later), job)
        labels = np.array([[int(v) for v in src['feedback'][i]] for i in earlier])
        correction = ((gaps[earlier] > 0) != labels).any(axis=1)
        require(correction.tolist() == record['corrections'], 'changed lessons')
        fields = []
        for bit in (0, 1):
            buf = reader.header('medium', src['profile'], src['jobs'][job], bit)
            for i in earlier:
                buf = reader.attach(buf, src['feedback'][i][bit], gaps[i, bit], features[i, bit])
            name = f'catalog/{job}-{bit}-medium.bin'
            file = (folder/name).read_bytes()
            require(file == reader.seal(buf) and sha256(file).hexdigest() == pins[name], name)
            x = reader.unit(features[earlier+later, bit].astype('f8'))
            # Stored teacher gaps are float32. Query gaps were not rounded in the original.
            p = np.tanh(gaps[earlier, bit].astype('f4').astype('f8') / 3)
            q = np.tanh(gaps[later, bit] / 3)
            fields.append((x, p, labels[:, bit]*2.-1, q))
        tasks[job] = fields
    return tasks, old


def run(folder, dest):
    os.umask(0o077)
    dest.mkdir()
    start = monotonic_ns()
    tasks, records = load(folder)
    built = monotonic_ns()
    out = np.empty((20, N), dtype='<u2')
    minimum = 1.
    n = 0
    for j, key in enumerate(sorted(tasks)):
        pair = np.zeros(N, dtype='<u2')
        for bit, field in enumerate(tasks[key]):
            votes, nearest = enumerate_field(*field)
            minimum = min(minimum, nearest)
            pair |= votes << (8*bit)
        old = records[key]
        c = sum(int(y) << i for i, y in enumerate(old['corrections']))
        masks = [0, N-1, c, N-1-c] + [N-1-(1 << i) for i in range(16)]
        for m, guesses in zip(masks, old['outputs'], strict=True):
            word = sum(int(g[b]) << (i+8*b) for i, g in enumerate(guesses) for b in (0, 1))
            require(pair[m] == word, f'control {key}, {m}')
            n += len(guesses)
        out[j] = pair
        print('catalogs', j+1, 'masks', (j+1)*N, 'seconds', (monotonic_ns()-built)/1e9, flush=True)
    require(n == 3200, 'coverage')
    end = monotonic_ns()
    payload = out.tobytes()
    (dest/'votes.zlib').write_bytes(zlib.compress(payload, level=9))
    record = dict(python=sys.version.split()[0], numpy=np.__version__,
                  raw_sha256=sha256(payload).hexdigest(), controls=n,
                  closest_score=minimum, preparation_ns=built-start, enumeration_ns=end-built,
                  total_ns=monotonic_ns()-start, maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  platform=sys.platform)
    (dest/'run.json').write_text(json.dumps(record, sort_keys=True)+'\n')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    args = argparse.ArgumentParser()
    args.add_argument('recording', type=Path)
    args.add_argument('destination', type=Path)
    opts = args.parse_args()
    run(opts.recording, opts.destination)
