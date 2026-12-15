"""Replay the exact teacher on the student's support and on its complement."""
from contextlib import contextmanager
from pathlib import Path
import json
import sys

import torch as t
from common import NAMES, HERE, check, emit, runtime
from live import Resident, attach, preflight, rows, PROBES


@contextmanager
def mask(session, label):
    from full_lora import Overlay
    serve = session.serve
    original = serve.public
    update = {}
    zeros = {}
    active = 0
    def enable(pair, included):
        nonlocal active
        if included:
            active += sum(v.nbytes for v in pair)
            return pair
        a,b = pair
        if b.shape not in zeros:
            zeros[b.shape] = t.zeros_like(b)
        return a,zeros[b.shape]
    kept = [0,0]
    for (i,k),pair in original.attn.items():
        qkv = k in NAMES[:3]
        include = label=='attention' or (label=='qkv' and qkv) or (label=='rest' and not qkv)
        update[i,k] = enable(pair,include)
        if include:
            kept[0 if qkv else 1] += 1
    check(kept=={'zero':[0,0],'qkv':[72,0],'rest':[0,72],'attention':[72,72]}[label], 'coverage')
    hidden = label=='rest'
    experts = {i:{k:enable(v,hidden) for k,v in bank.items()} for i,bank in original.experts.items()}
    head = enable(original.head,hidden)
    check(len(experts)==24 and all(len(e)==3 for e in experts.values()), 'incomplete experts')
    import os
    overlay = Overlay(os.environ['ROUTED'],update,experts,head)
    check(serve.public is original and len(update)==144,'teacher')
    try:
        serve.public = overlay
        emit(event='mask', arm=label, qkv=kept[0], other_attention=kept[1], experts_and_head=hidden,
             active_bytes=active, zeros_bytes=sum(z.nbytes for z in zeros.values()))
        yield
    finally:
        serve.public = original


def main(out):
    runtime('st14_coverage','TASKS.sha256')
    ref = [json.loads(s) for s in (HERE/'receipts/reference.jsonl').read_text().splitlines()]
    expected, = [r['sha'] for r in ref if r.get('event')=='active' and r['arm']=='teacher']
    tok = attach()
    preflight(tok)
    session = Resident(tok)
    with session.teacher():
        check(session.facts()['sha']==expected,'teacher mismatch')
        for label in ('zero','qkv','rest','attention'):
            with mask(session,label):
                facts = session.facts()
                emit(event='active', arm=label, **facts)
                if label=='zero':
                    check(facts['sha']==PROBES,'disabled overlay mismatch')
                else:
                    session.decode(rows(tok,'dev'), label, out)
            root = session.facts()['sha']
            check(root==expected,'teacher drift')
            emit(event='recovered_teacher', arm=label, sha=root)
    session.verify('coverage',full=True)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
