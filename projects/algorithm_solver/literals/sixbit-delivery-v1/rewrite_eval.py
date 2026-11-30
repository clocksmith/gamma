"""Compare emitted JS variants at K=64, then independently specialize their ID menus."""
import base64
import hashlib
import json
import struct
import subprocess
import time
import zlib
from collections import Counter
from pathlib import Path

import archive
import method

HERE = Path(__file__).resolve().parent


def variants(raw):
    proc = subprocess.run(
        ['node', str(HERE / 'rewrites/variants.cjs')],
        input=''.join(json.dumps(base64.b64encode(b).decode())+'\n' for b in raw),
        capture_output=True, text=True, check=True
    )
    result = []
    for original, line in zip(raw, proc.stdout.removesuffix('\n').split('\n') if raw else [], strict=True):
        row = json.loads(line)
        if row.get('identity'):
            result.append((row['status'], original, original, [original]))
        else:
            result.append((row['status'], row['canonical'].encode(), row['minified'].encode(),
                           [v.encode() for v in row['choices']]))
    return result


def sidecar(originals, edits):
    """SBR1 contains seek offsets and independently decodable DEFLATE inverse patches."""
    pieces = []
    for original, edit in zip(originals, edits, strict=True):
        if original == edit:
            pieces.append(b'')
            continue
        zdict = edit[-32768:]
        enc = zlib.compressobj(9, zlib.DEFLATED, -15, zdict=zdict)
        pieces.append(enc.compress(original) + enc.flush())
    ends = [0]
    for piece in pieces:
        ends.append(ends[-1] + len(piece))
    if ends[-1] == 0:
        return b''  # The published no-sidecar convention means all bytes are original.
    blob = b'SBR1' + struct.pack('>H', len(pieces))
    blob += struct.pack(f'>{len(ends)}I', *ends) + b''.join(pieces)
    assert recover(blob, edits) == originals
    return blob


def recover(blob, edits):
    if not blob:
        return list(edits)
    if blob[:4] != b'SBR1' or int.from_bytes(blob[4:6], 'big') != len(edits):
        raise ValueError('invalid inverse sidecar')
    n = len(edits)+1
    offsets = struct.unpack(f'>{n}I', blob[6:6+4*n])
    payload = blob[6+4*n:]
    if offsets[0] or offsets[-1] != len(payload) or list(offsets) != sorted(offsets):
        raise ValueError('invalid inverse offsets')
    out = []
    for i, edit in enumerate(edits):
        data = payload[offsets[i]:offsets[i+1]]
        if data:
            dec = zlib.decompressobj(-15,zdict=edit[-32768:])
            orig = dec.decompress(data)+dec.flush()
            if not dec.eof or dec.unused_data:
                raise ValueError('invalid patch')
            out.append(orig)
        else:
            out.append(edit)
    return out


def run(names, raw, vocab, frozen_plan, cap=64):
    start = time.perf_counter()
    raw = list(raw)
    options = variants(raw)
    choices = [row[3] for row in options]
    scores = method.encode([item for group in choices for item in group],vocab,frozen_plan)
    score_iter = iter(len(p)+sum(i<0 for i in p) for p in scores)
    guided = [min(zip((next(score_iter) for _ in group), range(len(group)), group))[2] for group in choices]
    modes = {'unchanged':raw,'terser_format_mangle':[r[2] for r in options],
             'canonical_parameters':[r[1] for r in options],'vocabulary_parameters':guided}
    result = {'status_counts':dict(Counter(r[0] for r in options)), 'files':len(raw), 'cap':cap,
              'distinct_variants_considered':sum(map(len,choices)), 'rows':[]}
    memo = {}
    for form, docs in modes.items():
        inverse = sidecar(raw,docs)
        assert recover(inverse,docs) == raw
        key = tuple(docs)
        if key not in memo:
            plans = method.fit(docs,vocab,cap)
            memo[key] = plans
        else:
            plans = memo[key]
        for name, p in [('frozen', frozen_plan),('batch_ordinary',plans['ordinary_tokens']),
                        ('batch_sixbit',plans['sixbit_tokens'])]:
            row = archive.score(names,docs,vocab.entries,p.ids,method.encode(docs,vocab,p))
            keep = ['tokens','standalone_bytes','installed_bytes','entries_including_escape','escaped_bytes',
                    'standalone_sha256','installed_sha256']
            result['rows'].append(dict({k:row[k] for k in keep}, form=form, menu=name,
                changed_files=sum(a!=b for a,b in zip(docs,raw)),
                inverse_bytes=len(inverse),inverse_sha256=hashlib.sha256(inverse).hexdigest(),
                exact_original_installed_bytes=row['installed_bytes']+len(inverse),
                exact_original_standalone_bytes=row['standalone_bytes']+len(inverse)))
    result['elapsed_s'] = time.perf_counter()-start
    return result
