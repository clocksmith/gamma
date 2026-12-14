"""Tiled independent reference and actual scalar transactions on the three FP32 arrays."""
from __future__ import annotations
import json,hashlib,sys
import numpy as np
from handoff import receive
import expect
from cells_range import choose,enum,good,store,ROOT,SIGN,G,need
from measure_codes import read,load,gs
from site_runtime import Sites

TRAIL=['A','B','C','Q','AB','BA','ABC','BC']


def observe(b,state,weights,programs):
    plans=expect.spec(state,programs)
    single=state in ('A','Q')
    records={}
    left,right=expect.columns(0)
    lookup=enum(b)[1]
    for site,x in weights.items():
        h=hashlib.sha256()
        energy=err=err_old=mx=0.
        n_changed=n_miss=n_frac=blocked=delta=0
        for lo in range(0,len(x),48):
            source=x[lo:lo+48]
            w=source.view('u4')
            raw=source.astype('f8')
            need(not (w&65535).any(),'BF16 base')
            cells=lookup[w>>16]
            n,r=cells[:,:,0].copy(),cells[:,:,1]
            allow=np.ones(w.shape,dtype=bool)
            if state=='Q':
                expect.elemental(n,allow,plans[site],lo)
            else:
                for op in plans[site]:
                    need(expect.group(n,allow,op,lo)==0 and good(b,n,r).all(),'stack reference')
            need(good(b,n,r).all(),'final')
            out=store(b,n,r)
            h.update(out.tobytes())
            n_changed+=int((w!=out).sum())
            if not single:continue
            old=(raw*G==np.trunc(raw*G))&(w!=SIGN)
            before=np.floor(raw*G+.5).astype('i8')
            want=before.copy()
            if state=='Q':
                target=expect.product(plans[site],lo,len(x[lo:lo+48]))
                want+=expect.nearest(target)
                addr=~old
            else:
                expect.group(want,allow,plans[site][0],lo)
                target=want-before
                addr=np.zeros_like(old)
                addr[:,left]=addr[:,right]=~(old[:,left]&old[:,right])
            baseline=(want/G).astype('f4').view('u4')
            baseline[addr|~old]=w[addr|~old]
            n_miss+=int(addr.sum())
            n_frac+=int((~old).sum())
            blocked+=int(((w==out)&addr&(np.abs(target)>=.5)).sum())
            delta+=int(((baseline!=out)&~addr).sum())
            goal=raw+target/G
            energy+=float(((target/G)**2).sum())
            deviation=out.view('f4')-goal
            err+=float((deviation**2).sum())
            err_old+=float(((baseline.view('f4')-goal)**2).sum())
            mx=max(mx,float(abs(deviation).max()))
        note=dict(changed=n_changed,digest=h.hexdigest())
        if single:note.update(energy=energy,squared=err,skipped_squared=err_old,worst=mx,
               coarse_difference=delta,old_skipped=n_miss,offgrid=n_frac,unchanged_despite_request=blocked)
        records[str(site)]=note
    return records


def one(b,weights,programs,previous):
    choose(b)
    e=Sites(weights,3)
    archive=previous[-1]
    checks={}
    restore={}
    log=[]
    def move(state):
        r=e.move(tuple(programs[k] for k in state))
        need(r['total'][:3]==[0,0,0],'refused')
        need(r['sha']==restore.setdefault(state,r['sha']),'path')
        if b==7:
            expected=archive['singles'][state]['install']['sha'] if state else archive['root']
            need(r['sha']==expected,'previous code image')
        log.append(dict(state=state,**r))
    for state in TRAIL:
        report=observe(b,state,weights,programs)
        move(state)
        for i,x in weights.items():
            obs=report[str(i)]
            need(hashlib.sha256(x.tobytes()).hexdigest()==obs['digest'] and
                 log[-1]['site'][str(i)][3]==obs['changed'],'image disagreement')
            if state in ('A','Q'):
                saved=previous[1]['singles'][state]['stats'][str(i)]
                need(saved['skipped']==obs['old_skipped'] and
                     abs(obs['skipped_squared']-saved['loss']/G**2)<1e-10,'skip baseline')
        checks[state]=report
        move('')
    for state in ('A','AB','ABC','BC','C',''):move(state)
    need(e.origin==e.current and gs.anchors(weights)==e.origin and
         restore['BA']!=restore['AB'] and log[-3]['operations']==5,'return')
    return dict(bits=b,root=e.origin,expected=checks,log=log)


def run():
    programs=load()
    data=receive(sys.stdin.buffer,read(ROOT/'response/domain.json'))
    old=[json.loads(l) for l in (ROOT/'residues/observed.jsonl').read_text().splitlines()]
    need(old[0]['origin']==gs.anchors(data) and
         {k:gs.sha(v).hex() for k,v in programs.items()}==old[0]['packets'],'identity')
    print(json.dumps(old[0],sort_keys=True),flush=True)
    for b in (7,3,1):
        print(json.dumps(one(b,data,programs,old),sort_keys=True,allow_nan=False),flush=True)
        print('verified',b,file=sys.stderr)


if __name__=='__main__':run()
