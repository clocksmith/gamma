"""Preserve one family subset of the ST14 direct int8 edit, without refitting."""
from hashlib import sha256
from pathlib import Path
import os
import struct
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'inkling_warp_v14'
sys.path.insert(0, str(OLD))
from common import check, emit, raw, runtime, sha
from live import Resident, attach, rows
from packet import Engine, RANK1, RAW, SITE, decode
from play import stamps

FULL = '5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197'
LIBRARY = 'b2d8ffc81e3be3fe25faa9db33ce3cbd41c274003d346cd133592f832d8d17ca'
SPLIT = {'gates': (3,), 'qkv': (0, 1, 2)}


def source():
    blob = (OLD / 'task_packets/rank1.bin').read_bytes()
    p = decode(blob)
    check(sha(blob) == FULL and p.mode == RANK1 and p.alignment == RAW, 'packet')
    check(all(s[0] for s in p.sites), 'inactive site in source')
    return blob


def masked(blob, families):
    part = bytearray(blob[:-32])
    for i in range(96):
        if i % 4 not in families:
            struct.pack_into('<q', part, len(part) - SITE.size * (96 - i), 0)
    result = bytes(part) + sha256(part).digest()
    p, q = decode(blob), decode(result)
    check(p.factors == q.factors, 'coefficients changed')
    for i, (a, b) in enumerate(zip(p.sites, q.sites, strict=True)):
        check(b == (a if i % 4 in families else (0, *a[1:])), 'site metadata')
    return result


def fingerprints(words):
    return [sha(raw(w)) for w in words]


def run(out, library):
    runtime('st15_mask', 'dev-prompts.json')
    check(sha(library.read_bytes()) == LIBRARY and not os.getenv('LANG_FILES'), 'inputs')
    tok = attach()
    items = rows(tok, 'dev')
    blob = source()
    variants = {arm: masked(blob, keep) for arm, keep in SPLIT.items()}
    emit(event='inputs', count=len(items), source=sha(blob), library=LIBRARY,
         variants={k: sha(v) for k,v in variants.items()})
    check(len(items) == 16, 'prompt count')
    if '--check' in sys.argv:
        return
    model = Resident(tok)
    engine = Engine(library, model.weights)
    initial = stamps(model.weights)
    before = fingerprints(model.weights)
    with engine.installed(blob):
        full = fingerprints(model.weights)
        facts = model.facts()
        check(facts['sha'] == 'f09ae425476cb4df1e9776d3fe052827033a9a6bfc7cee0f9ed82bc4fee29037', 'reference')
        emit(event='sites', before=before, full=full, initial=initial, facts=facts)
    check(stamps(model.weights) == initial, 'initial recovery')
    model.verify('rank1', full=True)
    for arm, keep in SPLIT.items():
        with engine.installed(variants[arm]) as timing:
            current = fingerprints(model.weights)
            enabled = [i for i in range(96) if i % 4 in keep]
            check(current == [full[i] if i in enabled else before[i] for i in range(96)], 'wrong mask')
            emit(event='active', arm=arm, sites=current, count=len(enabled), install=timing[0],
                 changed=sum(a!=b for a,b in zip(current,before,strict=True)),
                 words=sum(model.weights[i].numel() for i in enabled), **model.facts())
            model.decode(items, arm, out)
        check(stamps(model.weights) == initial, 'recovery')
        model.verify(arm, full=True)
        emit(event='closed', arm=arm, undo=timing[1], **initial)
    emit(event='complete', count=len(variants))


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
