"""NVFP4 bytes for the experts of layers 20 to 23, one expert at a time, with the best scale for each block of 16.

python3 make_experts.py CHECKPOINT OUT   Reads the checkpoint, writes only into the new folder OUT. It needs numpy and one core.
Each written expert is read back from disk, and its values must equal the ones that were measured.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import nvfp4

SEARCH = 12


def main(root, out):
    m = json.loads((root/'manifest.json').read_text())

    def pull(name, start, count):
        x, pos, parts = m['tensors'][name], 0, []
        for p in x.get('spans') or [x]:
            a, b = max(start, pos), min(start + count, pos + p['size'])
            if a < b:
                with (root/m['shards'][p.get('shardIndex', p.get('shard'))]['filename']).open('rb') as f:
                    f.seek(p['offset'] + a - pos)
                    parts.append(f.read(b - a))
            pos += p['size']
        got = b''.join(parts)
        assert len(got) == count and pos == x['size'], name
        return np.frombuffer(got, np.uint8)

    out.mkdir()
    index = {}
    for layer in range(20, 24):
        for part, cols in (('gate_up_proj', 2304), ('down_proj', 1152)):
            name = f'model.layers.{layer}.mlp.experts.{part}'
            assert m['tensors'][name]['shape'] == [128, 2304, cols] and m['tensors'][name]['dtype'] == 'F8_E4M3', name
            amax, change, plain, files = [], [], [], {k: out/f'{name}{k}.bin' for k in ('', '_scale')}
            with files[''].open('xb') as fw, files['_scale'].open('xb') as fs:
                for e in range(128):
                    x = nvfp4.decode_mxfp8(pull(name, e*2304*cols, 2304*cols).reshape(2304, cols), pull(name + '_scale', e*72*cols, 72*cols).reshape(2304, cols//32))
                    assert np.isfinite(x).all(), (name, e)
                    size = np.sqrt((x**2).sum())
                    rel = lambda q: float(np.sqrt(((nvfp4.decode(*q) - x)**2).sum())/size)
                    q = nvfp4.encode(x, search=SEARCH)
                    change.append(rel(q))
                    if e % 16 == 0:
                        plain.append(rel(nvfp4.encode(x)))
                    amax.append(q[2])
                    fw.write(q[0].tobytes())
                    fs.write(q[1].tobytes())
                    fw.flush(), fs.flush()
                    w = np.fromfile(files[''], np.uint8, offset=e*1152*cols).reshape(2304, cols//2)
                    s = np.fromfile(files['_scale'], np.uint8, offset=e*144*cols).reshape(2304, cols//16)
                    assert np.array_equal(w, q[0]) and np.array_equal(s, q[1]), (name, e)
            np.array(amax, np.float32).tofile(out/f'{name}_amax.bin')
            index[name] = dict(change=[min(change), float(np.median(change)), max(change)], worst=int(np.argmax(change)), formula_change=float(np.median(plain)), denominator=2688.0,
                               sha256={f.name: sha256(f.read_bytes()).hexdigest() for f in (*files.values(), out/f'{name}_amax.bin')})
            print(name, {k: v for k, v in index[name].items() if k != 'sha256'}, flush=True)
    (out/'index.json').write_text(json.dumps(dict(format='NVFP4', search=SEARCH, model=m['modelId'], tensors=index), indent=1))
    print('done', len(index))


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
