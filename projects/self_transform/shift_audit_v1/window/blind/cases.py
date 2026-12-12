"""Frozen UCI hourly bike sharing streams. Run directly to verify all hashes."""
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent
ZIP = HERE.parent / 'bike.zip'
MANIFEST = HERE / 'manifest.json'


def _rng(channel):
    key = (HERE / 'seed').read_bytes() + channel.encode('ascii')
    seed = int.from_bytes(hashlib.sha256(key).digest(), 'big')
    return np.random.Generator(np.random.PCG64(seed))


def _onehot(x, count):
    indices = x.astype(np.int64)
    assert np.all(x == indices) and 0 <= indices.min() <= indices.max() < count
    return np.eye(count)[indices]


def cases():
    """Yield name, C-contiguous features, target vector, prefix length and batch size."""
    p, b, t, d = 48, 48, 128, 384
    n = (p + t) * b
    with zipfile.ZipFile(ZIP) as z, z.open('hour.csv') as f:
        columns = f.readline().decode('ascii').strip().split(',')
        required = ('instant', 'hr', 'weekday', 'workingday', 'holiday', 'season',
                    'weathersit', 'temp', 'atemp', 'hum', 'windspeed', 'cnt', 'registered')
        data = np.loadtxt(f, delimiter=',', skiprows=8000, usecols=[columns.index(k) for k in required])
    instant, hr, weekday, working, holiday, season, weather, temp, atemp, hum, wind, cnt, registered = data.T
    assert np.array_equal(instant, np.arange(8001, 17380))
    features = np.column_stack((_onehot(hr, 24), _onehot(weekday, 7), working, holiday,
                                _onehot(season-1, 4), _onehot(weather-1, 4),
                                temp, atemp, hum, wind, np.ones(len(hr))))
    assert features.shape == (len(hr), 46)
    offsets = _rng('starts').choice(len(hr) - n + 1, size=12, replace=False)
    for i, start in enumerate(offsets):
        name = f'bike_{i+1:02d}'
        span = slice(start, start+n)
        w = _rng(name).standard_normal((features.shape[1], d))
        X = np.einsum('ij,jk->ik', features[span], w, order='C', optimize=False)
        X /= np.sqrt(features.shape[1])
        np.maximum(X, 0., out=X)
        y = (cnt, registered)[i % 2][span] / 500.
        yield name, X, y, p, b


def _manifest():
    streams = {}
    for name, X, y, p, b in cases():
        assert name == f'bike_{len(streams)+1:02d}' and (p, b) == (48, 48)
        assert X.shape == (8448, 384) and y.shape == (8448,)
        assert X.dtype == y.dtype == np.float64
        assert X.flags.c_contiguous and y.flags.c_contiguous
        assert np.isfinite(X).all() and np.isfinite(y).all()
        assert X.min() >= 0. and y.min() >= 0.
        h = hashlib.sha256(f'{name} {p} {b} 128 384\n'.encode('ascii'))
        h.update(X.astype('<f8', copy=False))
        h.update(y.astype('<f8', copy=False))
        streams[name] = h.hexdigest()
    assert len(streams) == 12
    files = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
             for path in (HERE / 'cases.py', HERE / 'seed', ZIP)}
    return {'files_sha256': files, 'streams_sha256': streams}


if __name__ == '__main__':
    content = (json.dumps(_manifest(), sort_keys=True, indent=2) + '\n').encode()
    if not MANIFEST.exists():
        with MANIFEST.open('xb') as f:
            f.write(content)
    if MANIFEST.read_bytes() != content:
        raise ValueError('Frozen holdout changed')
    print(hashlib.sha256(content).hexdigest())
