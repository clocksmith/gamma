"""Rebuild a fixed holdout suite. Run directly to check the full manifest."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent
RAW = Path.home() / 'deco-scratch/self-transform-external-transfer/data/MNIST/raw'
MANIFEST = HERE / 'manifest.json'


def _rng(key):
    raw = hashlib.sha256((HERE / 'seed').read_bytes() + key.encode('ascii')).digest()
    return np.random.Generator(np.random.PCG64(int.from_bytes(raw, 'big')))


def _digits():
    n = 40000
    with (RAW / 'train-images-idx3-ubyte').open('rb') as f:
        f.seek(16 + 20000 * 784)
        x = np.fromfile(f, np.uint8, n * 784).reshape(n, 784)
    with (RAW / 'train-labels-idx1-ubyte').open('rb') as f:
        f.seek(8 + 20000)
        y = np.fromfile(f, np.uint8, n).reshape(n)
    return x, y, (y % 2 == 1, y < 5), (y, x.sum(axis=1), np.arange(n), x[:, 14*28:].sum(axis=1))


def _har():
    with zipfile.ZipFile(HERE.parent / 'har.zip') as outer:
        inner = io.BytesIO(outer.read('UCI HAR Dataset.zip'))
    with zipfile.ZipFile(inner) as z:
        def load(stem, dtype):
            with z.open('UCI HAR Dataset/train/' + stem + '_train.txt') as f:
                return np.loadtxt(f, dtype=dtype)
        x = load('X', np.float64).reshape(7352, 561)
        y = load('y', np.int64).reshape(7352)
        uid = load('subject', np.int64).reshape(7352)
    return x, y, (y <= 3, y == 1), (y, uid, np.arange(len(y)), x[:, 0])


def cases():
    """Yield (name, X, y, number of prefix batches, batch size)."""
    for domain, source, p, b, t in (
            ('mnist', _digits, 16, 128, 128), ('har', _har, 20, 64, 92)):
        raw, labels, targets, shifts = source()
        n = (p + t) * b
        for i in range(12):
            name = f'{domain}_{i+1:02d}'
            ids = _rng(name + '/rows').permutation(len(labels))[:n]
            if i >= 8:
                ids = ids[np.argsort(shifts[i - 8][ids], kind='stable')]
            if len(np.unique(ids)) != n:
                raise ValueError(name)
            y = np.where(targets[i % 2][ids], 1., -1.)
            if domain == 'mnist':
                weights = _rng(name + '/weights').standard_normal((784, 384))
                X = np.einsum('ij,jk->ik', raw[ids] / 255., weights, optimize=False, order='C')
                X /= 8.
                np.maximum(X, 0., out=X)
            else:
                X = np.ascontiguousarray(raw[ids])
            yield name, X, y, p, b


def _digest_cases():
    hashes = {}
    for name, X, y, p, b in cases():
        d, t = (384, 128) if name.startswith('mnist_') else (561, 92)
        assert X.shape == ((t+p)*b, d) and y.shape == (len(X),)
        assert X.dtype == y.dtype == np.float64
        assert X.flags.c_contiguous and y.flags.c_contiguous
        assert np.isfinite(X).all() and set(np.unique(y)) == {-1., 1.}
        assert name not in hashes
        h = hashlib.sha256(f'{name} {p} {b} {t} {d}\n'.encode('ascii'))
        h.update(X.astype('<f8', copy=False))
        h.update(y.astype('<f8', copy=False))
        hashes[name] = h.hexdigest()
    assert len(hashes) == 24
    return {'streams_sha256': hashes, 'files_sha256': {
        key: hashlib.sha256((HERE / key).read_bytes()).hexdigest()
        for key in ('cases.py', 'seed')}}


if __name__ == '__main__':
    data = (json.dumps(_digest_cases(), sort_keys=True, indent=2) + '\n').encode()
    if not MANIFEST.exists():
        with MANIFEST.open('xb') as f:
            f.write(data)
    if MANIFEST.read_bytes() != data:
        raise ValueError('Frozen suite changed')
    print(hashlib.sha256(data).hexdigest())
