"""Find which updates carry two working Hemlock specialists, then record one's layer changes.

compact: the trained rank-one edit (ST14 direct fit), limited to its Q, K and V updates.
public:  the published LoRA specialist, split into attention, experts and vocabulary head.
"""
from collections import defaultdict
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import os
import struct
import sys

import torch as t

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'inkling_warp_v14'
sys.path.insert(0, str(OLD))
from common import NAMES, check, emit, raw, runtime, sha
from live import Resident, attach, rows
from packet import Engine, RANK1, RAW, SITE, decode
from play import stamps

FULL = '5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197'
LIBRARY = 'b2d8ffc81e3be3fe25faa9db33ce3cbd41c274003d346cd133592f832d8d17ca'
TEACHER = '830a4d2afeaa8a9c9f19f33132314adf6cae566adca95360ae8374792a8118dd'
BLOCKS = {'stem': range(0, 6), 'core': range(6, 18), 'coda': range(18, 24)}
EVERY = tuple(range(24))
QKV = (0, 1, 2)


def outside(name):
    return tuple(i for i in EVERY if i not in BLOCKS[name])


# arm: (layers kept, families kept)
COMPACT = {'all': (EVERY, QKV),
           'only_q': (EVERY, (0,)), 'only_k': (EVERY, (1,)), 'only_v': (EVERY, (2,)),
           'drop_q': (EVERY, (1, 2)), 'drop_k': (EVERY, (0, 2)), 'drop_v': (EVERY, (0, 1)),
           **{'only_' + b: (tuple(BLOCKS[b]), QKV) for b in BLOCKS},
           **{'drop_' + b: (outside(b), QKV) for b in BLOCKS}}

# arm: (attention output updates, expert layers, expert slots, vocabulary head)
UP, DOWN = ('gate_proj', 'up_proj'), ('down_proj',)
PUBLIC = {'no_attention': (False, EVERY, UP + DOWN, True),
          'experts': (False, EVERY, UP + DOWN, False),
          'head': (False, (), (), True),
          'no_head': (True, EVERY, UP + DOWN, False),
          'no_experts': (True, (), (), True),
          'no_down': (True, EVERY, UP, True),
          'no_up': (True, EVERY, DOWN, True),
          **{'only_' + b: (True, tuple(BLOCKS[b]), UP + DOWN, True) for b in BLOCKS},
          **{'drop_' + b: (True, outside(b), UP + DOWN, True) for b in BLOCKS}}


def masked(blob, layers, families):
    part = bytearray(blob[:-32])
    for i in range(96):
        if i // 4 not in layers or i % 4 not in families:
            struct.pack_into('<q', part, len(part) - SITE.size * (96 - i), 0)
    result = bytes(part) + sha256(part).digest()
    p, q = decode(blob), decode(result)
    check(p.factors == q.factors, 'coefficients changed')
    live = [i for i, s in enumerate(q.sites) if s[0]]
    check(live == [i for i in range(96) if i // 4 in layers and i % 4 in families], 'mask')
    return result


def capture(session, blob, split, out):
    """Keep the edited sites' inputs on every visit while the edit is active."""
    import backprop as bp
    from target_loss import trace
    features = defaultdict(list)
    items = rows(session.tok, split)
    at = session.model.attention
    check('read' not in vars(at), 'reader already replaced')
    original = at.read
    for start in range(0, len(items), 4):
        batch = items[start:start+4]
        tree, targets, total = trace(batch)
        select, offset = [], 0
        for row in batch:
            n = len(row['goal'])
            select.extend(tree.ends[offset + j*(n-1)//5] for j in range(6))
            offset += n

        def tap(x, i, name):
            if name in NAMES[:3]:
                features[4*i + NAMES.index(name)].append(x[select].clone())
            return original(x, i, name)
        at.read = tap
        try:
            bp.features(session.model, tree)
        finally:
            del at.read
    p = decode(blob)
    for i, blocks in sorted(features.items()):
        check(len(blocks) == len(items)//4*(3 if 6 <= i//4 < 18 else 1), 'missing visit')
        r, g = (t.frombuffer(bytearray(v), dtype=t.int8).float() for v in p.factors[i % 4])
        x = t.cat(blocks)
        y = (x @ g)[:, None] * r * (p.sites[i][0] / 2**38)
        check(bool(t.isfinite(y).all()) and float(y.norm()) > 0, 'target')
        file = out / f'{split}-{i}.pt'
        t.save((x, y), file)
        emit(event='target', split=split, site=i, rows=len(x), sha=sha(file.read_bytes()),
             energy=float(y.double().square().sum()), inputs=float(x.double().square().sum()))
    check(len(features) == 72, 'missing sites')


@contextmanager
def public(session, attention, layers, slots, head):
    from full_lora import Overlay
    serve = session.serve
    original = serve.public
    zeros, count = {}, defaultdict(int)

    def keep(pair, included, kind):
        if included:
            count[kind] += 1
            return pair
        a, b = pair
        if b.shape not in zeros:
            zeros[b.shape] = t.zeros_like(b)
        return a, zeros[b.shape]
    attn = {(i, k): keep(v, attention and k not in NAMES[:3], 'attention') for (i, k), v in original.attn.items()}
    experts = {i: {k: keep(v, i in layers and k in slots, 'experts') for k, v in bank.items()}
               for i, bank in original.experts.items()}
    top = keep(original.head, head, 'head')
    check(dict(count) == {k: n for k, n in (('attention', 72*attention), ('experts', len(layers)*len(slots)),
                                          ('head', int(head))) if n}, 'public mask')
    try:
        serve.public = Overlay(os.environ['ROUTED'], attn, experts, top)
        yield dict(count)
    finally:
        serve.public = original


def main(out, library):
    runtime('lora_function_locate', 'dev-prompts.json')
    check(sha(library.read_bytes()) == LIBRARY, 'library')
    blob = (HERE.parent / 'direct01' / 'rank1.bin').read_bytes()
    check(sha(blob) == FULL and decode(blob).mode == RANK1 and decode(blob).alignment == RAW, 'packet')
    packets = {arm: masked(blob, *keep) for arm, keep in COMPACT.items()}
    tok = attach()
    items = rows(tok, 'dev')
    check(len(items) == 16, 'prompts')
    emit(event='inputs', count=len(items), compact=list(COMPACT), public=list(PUBLIC))
    if '--check' in sys.argv:
        return
    session = Resident(tok)
    engine = Engine(library, session.weights)
    initial = stamps(session.weights)
    for arm, packet in packets.items():
        label = 'compact_' + arm
        with engine.installed(packet):
            emit(event='active', arm=label, packet=sha(packet), **session.facts())
            if arm == 'all':
                capture(session, packet, 'train', out)
                capture(session, packet, 'validation', out)
            session.decode(items, label, out)
        check(stamps(session.weights) == initial, 'undo')
        session.verify(label)
    with session.teacher():
        check(session.facts()['sha'] == TEACHER, 'public specialist')
        for arm, keep in PUBLIC.items():
            label = 'public_' + arm
            with public(session, *keep) as kept:
                emit(event='active', arm=label, groups=kept, **session.facts())
                session.decode(items, label, out)
        check(session.facts()['sha'] == TEACHER, 'public specialist drift')
    session.verify('locate', full=True)
    emit(event='complete', arms=len(COMPACT) + len(PUBLIC), **stamps(session.weights))


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
