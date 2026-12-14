"""Evaluate exactly the frozen 512-byte WH01 arm and its unchanged primary peers."""
import json,sys
from pathlib import Path
import score_duel as d
import score_signed as w
from contextlib import contextmanager

@contextmanager
def primary_roster():
    saved=(w.WALSH,w.EXTRAS,w.KEEP_ARMS)
    d.require(saved[0]==('walsh512','walsh1024','walsh2048'),'unexpected receipt roster')
    try:
        w.WALSH=('walsh512',)
        w.EXTRAS=tuple(w.INT8)+w.WALSH
        w.KEEP_ARMS=('q16',)+d.ADAPTERS+w.EXTRAS
        yield
    finally:
        w.WALSH,w.EXTRAS,w.KEEP_ARMS=saved

def collect(control,tested):
    import check_integer as ci
    root=tested/'runs'
    out=tested/'primary'
    costs=[]
    predictions=[]
    retain=[]
    for g in ci.GROUPS:
        key=g+'-512'
        row=ci.record_check(g,512,root,control)
        d.require(row==ci.raw(root/(key+'.receipt.json')),'trace mismatch')
        costs.append(row)
        predictions.extend(ci.lines(root/key/'post.jsonl')+ci.lines(root/key/'eval.jsonl'))
        retain.extend(ci.lines(root/key/'retention.jsonl'))
    for name,rows in [('predictions',predictions),('retention',retain)]:
        with (out/(name+'.jsonl')).open('x') as f:
            for r in rows:print(json.dumps(r,allow_nan=False),file=f)
    return dict(stack=ci.stack(root),costs=costs)

def report(kind,control,tested,cs=None,query=None):
    first=tested/'primary'
    manifest=d.decode((control/'manifest.json').read_text())
    if kind=='collect':
        return collect(control,tested)
    with primary_roster():
        if kind=='signed':
            out=w.evaluate(manifest,d.read_lines(control/'fits.jsonl'),d.read_lines(control/'results.jsonl'),
                           d.read_lines(first/'predictions.jsonl'),d.read_lines(first/'retention.jsonl'))
        elif kind=='coupling':
            import decision_check as c
            out=c.calculate(cs/'runs',control,first,manifest,d.decode((tested/'retain.json').read_text()))
        elif kind=='query':
            import query_score as q
            out=q.compute(query/'runs',control,first,cs/'primary')
        else:
            raise ValueError('stage')
    return dict(**out,pending_widths=[1024,2048])

def common(a,b):
    """All previously exposed scientific fields must be unchanged with the larger roster.

    The three all-competitor flags include all available widths. No interim
    inference on this field. More comparators can only make that test harder.
    """
    if isinstance(a,dict):
        d.require(isinstance(b,dict),'object')
        for k,v in a.items():
            if k=='pending_widths':
                d.require(v==[1024,2048] and k not in b,'pending')
            elif k in ('signed_alternatives','over_all','broader_binding'):
                d.require(k in b and (not b[k] or v),'wider comparison improved')
            else:
                d.require(k in b,'lost field '+k)
                common(v,b[k])
    else:
        d.require(a==b,'primary changed')

if __name__=='__main__':
    if sys.argv[1]=='common':
        before,after=map(Path,sys.argv[2:])
        common(d.decode(before.read_text()),d.decode(after.read_text()))
    else:
        print(json.dumps(report(sys.argv[1],*map(Path,sys.argv[2:])),indent=2,allow_nan=False))
