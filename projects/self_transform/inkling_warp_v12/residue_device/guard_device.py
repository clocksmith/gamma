"""Replay the host stress family on the deployed three-site FP32 buffer path."""
from pathlib import Path
import argparse,hashlib,json,time
import numpy as np
from pipe_gqa import Client,tree
from generate12 import key
from group_ops import SITES,BANDS,encode,Step,sha,anchors
from program12 import require as need
from site_runtime import Sites

TRAIL=('A','AB','ABC','BC','C','','B','BC','BA','A','','P','','M','','X','DEJ','J','JE','JED','ED','')
REFUSED={'X','DEJ','ED'}
MODES={'A':'A','B':'B','C':'C','P':'plus','M':'minus','X':'limit','D':'D','E':'E','J':'J'}


def registration(data,packets,labels,rejections=()):
    begin=time.perf_counter()
    s=Sites(data,3)
    refs={}
    frames={}
    table={}
    for name in dict.fromkeys(('',*labels)):
        seq=tuple(packets[k] for k in name)
        code=key(seq)
        table[name]=code
        if name in rejections:
            # The session needs a destination key for every request. If this
            # failed to reject, the impossible tree would also fail verification.
            frames[code]=['0'*64]*3
            continue
        if name:s.move(seq)
        refs[name]=s.current
        frames[code]=[tree(data[k],k) for k in SITES]
        if name:s.move(())
        need(s.current==s.origin==anchors(data),'reference inverse')
    need(len(frames)==len(table),'duplicate packet sequences')
    return dict(names=table,roots=frames,flat=refs,seconds=time.perf_counter()-begin)


def build(stress):
    table=stress['ops']
    out={}
    for k,name in MODES.items():
        a,p,q,u,v,r,s=table[name]
        fields=bytes(t&255 for t in (a,p,q,u,v))*BANDS
        # The high displacements are confined to the final 24 rows.
        signs=bytes([255 if r<0 else 0])*288
        mag=bytes([abs(r)]*96) if k not in 'XDEJ' else bytes(95)+bytes([abs(r)])
        out[k]=encode(tuple(Step(i,0,3,s,signs+mag,fields) for i in SITES))
    return out


def fixture(stress):
    w={}
    vals=np.arange(16384,dtype='u4')<<16
    raw=np.concatenate([vals,vals|0x80000000])
    for k in SITES:
        z=np.zeros((2304,8,3,128),dtype='u4')
        top=stress['maxima'][str(k)]
        for side in range(2):
            for j,sign in enumerate((-1,1)):
                r=(side*2+j)*32
                z[r:r+32,:,side,:]=raw.reshape(32,8,128)
                z[r:r+32,:,1-side,:].view('f4')[:]=sign*top
        # Fill a disjoint set of rows with mixtures and subnormals.
        rng=np.random.default_rng(7100+k)
        z[128:192]=rng.choice(raw,size=z[128:192].shape)
        # No large partner on both axes for this part of the fixture.
        z[128:192,:,1,:]=0
        if k==23:z[2303,7,0,127]=0x80000000
        w[k]=z.reshape(2304,-1).view('f4')
    return w


def event(kind,**kw):
    print(json.dumps(dict(kind=kind,**kw),allow_nan=False,sort_keys=True),flush=True)


def gate(software):
    raw=json.loads(Path('trials.json').read_bytes())
    bank=build(raw)
    data=fixture(raw)
    prior=registration(data,bank,TRAIL,REFUSED)
    need(prior['flat']['AB']!=prior['flat']['BA'],'non-commuting example')
    s=Sites(data,3)
    event('register',checks=prior,packets={k:sha(v).hex() for k,v in bank.items()})
    def advance(v):
        rng=np.random.default_rng(88129)
        for j,target in enumerate(TRAIL):
            seq=tuple(bank[k] for k in target)
            before=s.current
            fault=int(target in REFUSED)
            try:s.move(seq)
            except OverflowError as e:
                flags=[x[1] for x in e.args[0].values()]
                need(fault and s.current==before==anchors(data) and flags==[0,0,1],'unexpected veto')
            else:need(not fault and s.current==prior['flat'][target],'host state')
            if v:
                rec=v.move(target,fault)
                need(prior['flat'][rec['after']]==s.current,'host and device menu')
                event('move',i=j,record=rec,sha=s.current)
                if j not in (0,2,3,7,11,13,16,20,21):continue
                for site,weights in data.items():
                    x=rng.standard_normal((3,3072)).astype('f4')
                    ref=x.astype('f8')@weights.astype('f8').T
                    observed=v.read(site,x)
                    e=float(np.linalg.norm(ref-observed)/np.linalg.norm(ref))
                    event('product',i=j,site=site,error=e,peak=float(abs(observed-ref).max()))
                    need(e<.0001,'matmul')
            else:event('host',i=j,target=target,refused=fault,sha=s.current)
        need(not s.stack and s.current==s.origin==anchors(data),'return')
    if not software:
        advance(None)
        return
    with Client() as device:
        device.provision(data,bank,prior)
        event('start',device=device.first,meta=device.bound)
        advance(device)
        event('finish',receipt=device.finish())


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['software','host'])
    gate(p.parse_args().mode=='software')
