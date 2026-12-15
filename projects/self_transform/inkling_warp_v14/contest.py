"""Load every fitted packet from disk. Measure a single resident with no weight backup."""
import contextlib
import gc
from pathlib import Path
import json
import resource
import sys
from time import perf_counter

import torch as t
from basis import apply_vera, exact_codes, vera_matrices
from common import check, emit, NAMES, runtime, sha
from fit import capture_hashes
from integrity import digest
from live import Resident, attach, preflight, rows
from packet import Engine, Refusal, VERA, WAVE, REAL, decode


@contextlib.contextmanager
def unmerged(session, packet):
    """Charge the regenerated matrices. Their parameters are not learned."""
    at = session.model.attention
    original = at.read
    started = perf_counter()
    coeff = {}
    size = 0
    for i, w in enumerate(session.weights):
        if i % 4 != 3:
            r,g,s = exact_codes(packet, i, w)
            factors = vera_matrices(i)
            coeff[i] = (r,g,s,factors)
            size += r.nbytes + g.nbytes + sum(x.nbytes for x in factors)
    def read(x, i, key):
        y = original(x, i, key)
        if key in NAMES[:3]:
            y.add_(apply_vera(x, *coeff[i*4+NAMES.index(key)]))
        return y
    check('read' not in vars(at), 'existing hook')
    active = [dict(sign=1, ms=(perf_counter()-started)*1000, extra=size)]
    at.read = read
    try:
        yield active
    finally:
        started = perf_counter()
        del at.read
        coeff.clear()
        active.append(dict(sign=-1, ms=(perf_counter()-started)*1000))


def response_panel(session, capture):
    """Record only input/output probes. Do not save originals to reconstruct weights."""
    from basis import read_pairs
    hashes = capture_hashes(capture)
    panel = {}
    common = t.randn(64,2304,generator=t.Generator().manual_seed(1431))
    for i,w in enumerate(session.weights):
        if i%4 != 3:
            x,y = read_pairs(capture, hashes, 'validation', i)
            panel[i] = (x, y, x @ w.T, common, common @ w.T)
    return panel


def audit(session, panel, label, packet):
    """The 64 common rows measure diversity, never a full-rank certificate."""
    errors = []
    diagnostics = []
    for i, (x, y, old, probe, old_probe) in panel.items():
        response = session.model.attention.read(x, i//4, NAMES[i%4]) - old
        err = float((response-y).square().sum()/y.square().sum())
        errors.append(err)
        diff = session.model.attention.read(probe, i//4, NAMES[i%4]) - old_probe
        check(t.isfinite(diff).all() and t.isfinite(response).all(), 'response')
        d = diff.double()
        spectrum = t.linalg.eigvalsh(d @ d.T).clamp_min(0)
        total = float(spectrum.sum())
        k = dict(site=i, probe=sha(diff.numpy().tobytes()), power=total,
                 top4=float(spectrum[-4:].sum()/total) if total else None,
                 target_power_ratio=float(response.square().sum()/y.square().sum()))
        if packet.mode in (WAVE, REAL):
            a,b = packet.factors[i%4]
            k['rank_upper'] = min(len(a)-a.count(0),len(b)-b.count(0)) if packet.sites[i][0] else 0
        diagnostics.append(k)
    emit(event='response', arm=label, mean=sum(errors)/len(errors), errors=errors,
         family=[sum(errors[j::3])/24 for j in range(3)], sites=diagnostics)


def evaluate(session, engine, label, blob, out, panel=None):
    pkt = decode(blob)
    before = digest(session.weights)
    emit(event='opening', arm=label, packet=sha(blob), bytes=len(blob), initial=before)
    # The context manager also covers exceptions from a failed generation.
    activate = unmerged(session, pkt) if pkt.mode == VERA else engine.installed(blob)
    with activate as changes:
        if panel:
            audit(session, panel, label, pkt)
        emit(event='active', arm=label, install=changes[0], **session.facts())
        session.decode(rows(session.tok, 'dev'), label, out)
    check(before == digest(session.weights), 'weight drift')
    session.verify(label)
    emit(event='closed', arm=label, undo=changes[1], original=before,
         process_high_water_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    gc.collect()


def main(capture, fitted, out, library):
    runtime('st14_full_model', 'fit_packets')
    records = [json.loads(row) for row in (fitted/'events.jsonl').read_text().splitlines()]
    check((fitted/'status').read_text().strip() == '0', 'incomplete fit')
    packets = {}
    for r in records:
        if r.get('event') == 'packet':
            arm = r['arm']
            blob = (fitted/(arm+'.bin')).read_bytes()
            check(sha(blob) == r['digest'], 'packet mismatch')
            packets[arm] = blob
    check(len(packets) == 8, 'missing arms')
    tok = attach()
    preflight(tok)
    session = Resident(tok)
    engine = Engine(library, session.weights)
    panel = response_panel(session, capture)
    emit(event='panel', diagnostic_bytes=sum({x.data_ptr():x.nbytes for group in panel.values()
                                               for x in group}.values()),
         kernel=sha(library.read_bytes()))
    pristine = digest(session.weights)
    for label in ('wave','q2','vera','real','rank1','columns','fixed','canonical'):
        try:
            evaluate(session, engine, label, packets[label], out, panel)
        except Refusal as error:
            check(pristine == digest(session.weights), 'partial update')
            session.verify(label, full=True)
            emit(event='rejected', arm=label, reason=str(error), original=pristine)
    session.verify('all',full=True)


if __name__ == '__main__':
    main(*(Path(p).resolve() for p in sys.argv[1:]))
