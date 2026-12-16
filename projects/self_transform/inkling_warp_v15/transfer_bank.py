"""Test whether the same compact bank transfers across ordinary specializations."""
from contextlib import contextmanager, nullcontext
from pathlib import Path
import sys
from time import perf_counter as now

import torch as t

from mask import HERE, Resident, attach, check, emit, rows, runtime, sha, source
from mediation import TRACE
from programs import bind, experts, unpack
from resident_plan import ARMS, build, packet, unpack as recover
from resident_support import collect
from visits import activate
from width import blend, memory
from width_plan import BASE


@contextmanager
def restrict(run, chosen, tail):
    """Keep the selected IDs in original order even at ties. Use the normal eight-way mix."""
    meter = dict(calls=0, rows=0, decode_rows=0, restricted=0, agreement=0)
    service = run.serve
    saved = service.normal, service.faster
    ordered = [t.tensor(bank, dtype=t.long) for bank in chosen]

    def moe(m, x, w, i):
        check(m is run.model and TRACE[meter['calls'] % 48] == i, 'layer')
        meter['calls'] += 1
        meter['rows'] += len(x)
        incremental = hasattr(m, 'history') and m.history.tree is None
        if incremental:
            meter['decode_rows'] += len(x)
        p = t.sigmoid(x @ w['mlp.gate.weight'].T)
        scores = p + w['mlp.gate.e_score_correction_bias']
        ids = scores.argsort(dim=1, descending=True, stable=True)[:, :8].contiguous()
        if incremental or not tail:
            allowed = ordered[i]
            ranked = scores[:, allowed].argsort(dim=1, descending=True, stable=True)
            selected = allowed[ranked[:, :8]].contiguous()
            meter['restricted'] += len(x)
            meter['agreement'] += int((ids[:, :, None] == selected[:, None, :]).any(2).sum())
            ids = selected
        return blend(p.gather(1, ids), experts(service.api, x, w, i, ids, None), 8)
    try:
        service.normal, service.faster = (type('Compact', (c,), dict(moe=moe)) for c in saved)
        yield meter
        check(meter['calls'] > 0 and meter['calls'] % 48 == 0, 'schedule')
        check(meter['restricted'] == meter['decode_rows' if tail else 'rows'], 'boundary')
    finally:
        service.normal, service.faster = saved


def main(out, phase, method, expected):
    runtime('st15_transfer_bank', 'train,dev-prompts,retain')
    start = now()
    check(method in ARMS and phase in ('whole','tail'), 'protocol')
    learned = (HERE/'receipts/breadth01_attention1.bin').read_bytes()
    check(sha(learned) == BASE, 'packet')
    original = source()
    chosen = (HERE/f'receipts/resident01_{method}.bin').read_bytes()
    check(sha(chosen) == expected, 'support')
    recover(chosen)
    run = Resident(attach())
    begin = now()
    # This capture uses no correction and no demonstrations. The input pairs are identical.
    ranking = collect(run, {})
    plain = packet(build(method, ranking))
    with (out/'plain.bin').open('xb') as f:
        f.write(plain)
    emit(event='calibrated', seconds=now()-begin, method=method, phase=phase,
         profile=expected, plain=sha(plain), fresh=sha(learned), timed=sha(original),
         rankings=ranking)
    run.verify('calibration',full=True)
    controls = {'fresh':'71ccfc67ce4e87711ad1f4cb8b6523a814f977579a336b7e157769af22aa9f44',
                'timed':'8aea5eb2c793a486a50d065f17843bef9a8811e09e0750abdb0f8137ad579fa4',
                'shots':'1d71fc86783e4a2802809948aee26ff880505c4f451467cbce625786b307d'}
    for profile, program in [('fresh','shots'),('base','timed'),('base','fresh'),
                             ('fresh','timed'),('base','shots')]:
        begin = now()
        arm = profile + program
        data = chosen if profile == 'fresh' else plain
        ctx = {'fresh': lambda:bind(run, 'attention', unpack(learned, 'attention', 3)),
               'timed': lambda:activate(run, 'e101', original), 'shots':nullcontext}[program]
        with ctx(), restrict(run,recover(data),phase == 'tail') as meter:
            facts = run.facts()
            if phase == 'tail':
                check(facts['sha'] == controls[program], 'full prefill')
            emit(event='active',arm=arm,packet=sha(data),**facts)
            if facts['kept'] == 15:
                run.decode(rows(run.tok,'dev',program == 'shots'),arm,out)
        run.verify(arm,full=True)
        emit(event='closed',arm=arm,seconds=now()-begin,peak=memory(),**meter)
        check(now()-start < 40*60, 'time')
    emit(event='complete',seconds=now()-start,peak=memory())


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), *sys.argv[2:])
