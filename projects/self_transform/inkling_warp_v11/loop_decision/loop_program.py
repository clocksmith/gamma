"""Apply a frozen family on the actual grid without keeping a weight backup."""
import time
from pathlib import Path
import torch as t
import budget_map as bm
from fit_budget import rotate
from fit_real import read,MOD
from complex_map import sha
from measure import expanded_header,packed,LAYERS,svd,ARMS
from loop_inputs import need

KEYS=tuple((site,MOD) for site in LAYERS)

def prepare(st,params,source):
    start=time.perf_counter()
    before=read('prior.json')
    bm.header=expanded_header
    need(bm.alphabet_bytes('phase')==Path('alphabet.bin').read_bytes(),'codebooks')
    out={k:{} for k in ARMS}
    roots={}
    trace={}
    for k in KEYS:
        i=k[0]
        a,b=params[k]
        ref=before[str(i)]
        roots[k]=sha(st.q[k],st.scale[k])
        need(source==ref['sha'] and sha(a,b)==ref['factor'] and roots[k]==ref['initial'],'projection changed')
        u,v,_=svd(a,b,1.)
        info={}
        for name,body,extra in packed(i,roots[k],u,v):
            need(name in out and k not in out[name] and len(body)==bm.SIZE,'program roster')
            out[name][k]=body
            info[name]=dict(bytes=len(body),sha=sha(body),prior=ref['packets'][name]['packet'],detail=extra)
        trace[i]=info
    need(all(set(pk)==set(KEYS) for pk in out.values()),'missing projection')
    return out,roots,dict(packets=trace,elapsed_s=time.perf_counter()-start,
                          common_bytes={n:len(bm.alphabet_bytes(n)) for n in ('phase','vector')})

def move(st,roots,body,identity,sign):
    start=time.perf_counter()
    need(sign in (1,-1) and (sign<0 or identity==st.initial),'direction')
    need(set(roots)==set(body)==set(KEYS),'roster')
    actual,_=st.snapshot()
    need(actual==identity,'wrong grid')
    before=time.perf_counter()
    parms={}
    for key in KEYS:
        a,b,theta,live=bm.decode(body[key],key[0],roots[key])
        if not live and theta.any():b=rotate(b,-theta)
        parms[key]=(a,b,theta,live)
    decoded=time.perf_counter()
    # Exclusive caller. All packet data are immutable bytes. No forward between passes.
    for commit in (False,True):
        for key in KEYS:
            q=st.q[key].numpy()
            s=st.scale[key].numpy()
            bm.walk(q,s,*parms[key],sign,write=commit)
        if not commit:pre=time.perf_counter()
    end=time.perf_counter()
    checked,_=st.snapshot()
    changed=[]
    for site in KEYS:
        i,n=site
        label=f'model.layers.{i}.'+n
        if checked['codes'][label]!=identity['codes'][label]:changed.append(i)
    need(len(changed)==len(KEYS)==sum(value!=checked['codes'][p] for p,value in identity['codes'].items()),'wrong roster of writes')
    if sign==-1:need(checked==st.initial,'undo')
    record=dict(root=checked['root'],changed=changed,bytes=sum(map(len,body.values())),
            initial_check_s=before-start,decode_s=decoded-before,preflight_s=pre-decoded,
            commit_s=end-pre,verify_s=time.perf_counter()-end,elapsed_s=time.perf_counter()-start,
            expanded_bytes=sum(v.nbytes for vals in parms.values() for v in vals[:3]))
    return checked,record
