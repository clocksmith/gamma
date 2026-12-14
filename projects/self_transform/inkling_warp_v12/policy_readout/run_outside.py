"""Readout controls. Each feature comes from an unmodified prefill, with no generated tokens."""
from __future__ import annotations
import json,os,sys
from pathlib import Path
import numpy as np
from time import perf_counter as now
from policy_data import PREFACE,USER,COMMON,TASK,END,MODEL,TK,inputs,digest,render
from read_cases import pin,need
import outside as pc

DST=Path('outside-run')
TESTS={'A':['A-DEV'],'B':['B-DEV'],'joint':['AB-DEV','AB-DEV'],'split':['split-A','split-B']}
KEYS=('A-FIT','B-FIT','A-DEV','B-DEV','AB-DEV','split-A','split-B')


def prompts(tok):
    data,fit,requests,summary=inputs(tok)
    groups={'AB-DEV':requests['AB']['base']}
    for i,skill in enumerate('AB'):
        groups[skill+'-FIT']={r['case']:r['ids'] for r in fit[skill]}
        groups[skill+'-DEV']=requests[skill]['base']
        split={}
        for r in data['AB-DEV']:
            chunks=r['text'].split('\n')
            need(len(chunks)==2,'provided separator')
            split[r['key']]=tok.encode(PREFACE+USER+COMMON+TASK[skill]+chunks[i]+END+MODEL).ids
        groups['split-'+skill]=split
    return data,{k:groups[k] for k in KEYS},summary


def layout(groups):
    d={}
    for k,h in groups.items():
        need(len(h) in (8,16) and list(h)==sorted(h),'canonical order')
        d[k]=[]
        for j in range(0,len(h),8):
            chunk=dict(list(h.items())[j:j+8])
            d[k].append(dict(keys=list(chunk),tokens=sum(map(len,chunk.values())),
                hashes=pin(chunk),nodes=len({tuple(x[:z+1]) for x in chunk.values() for z in range(len(x))})))
    return d


def extract(m,seqs,meta):
    import backprop
    from run_policy import trie
    from run import model
    got=[]
    for row in meta:
        model.guard(32)
        start=now()
        p=trie([seqs[k] for k in row['keys']])
        feats=backprop.features(m,p).detach().numpy().astype('<f4',copy=True)
        stop=now()
        need(len(p.ids)==row['nodes'] and p.total==row['tokens'] and feats.shape==(8,pc.D),'features')
        need(np.isfinite(feats).all() and (feats!=0).any(),'finite')
        row.update(seconds=stop-start)
        m.conv=m.dist=None
        got.append(feats)
    return np.vstack(got)


def fit_all(features,data,precision):
    methods={}
    packets={}
    for skill in 'AB':
        name=skill+'-FIT'
        tick=now()
        labels=[render(*r['labels']) for r in data[name]]
        packet,info=pc.fit(features[name],labels,skill,precision)
        info['fit_s']=now()-tick
        start=now()
        decoded=pc.decode(packet)
        info['decode_s']=now()-start
        packets[skill]=decoded
        answer,p=pc.predict(features[name],decoded)
        info.update(bytes=len(packet),sha=digest(packet),expanded=decoded[1].nbytes+decoded[2].nbytes,
                    targets=sum(len(a.encode('ascii')) for a in decoded[0]),
                    fit_hits=sum(a==b for a,b in zip(labels,answer,strict=True)))
        with (DST/f'{skill}{precision}.bin').open('xb') as f:f.write(packet)
        methods[skill]=info
    results={}
    for kind,sites in TESTS.items():
        skills=kind if kind in ('A','B') else 'AB'
        at=now()
        out,logits={},{}
        for k,s in zip(skills,sites,strict=True):
            out[k],z=pc.predict(features[s],packets[k])
            logits[k]=z.tolist()
        raw=out[skills] if len(skills)==1 else [pc.assemble(a,b) for a,b in zip(out['A'],out['B'],strict=True)]
        wire=('\n'.join(raw)+'\n').encode('ascii')
        results[kind]=dict(serve_s=now()-at,bytes=len(wire),body=raw,scores=logits,sha=digest(wire))
    return dict(fits=methods,predictions=results)


def run():
    import torch
    from run import model,root,initialize,tokenizer
    import learn_seq as session
    import peft_session as ps
    import measure,stream12,group_ops
    from run_policy import SITE
    need(sys.argv[1:]==['--readout'] and torch.get_num_threads()==6,'operation')
    need(digest((root/'tokenizer.json').read_bytes())==TK and
         digest((root/'manifest.json').read_bytes())==group_ops.PIN.hex() and
         group_ops.PIN[:8]==pc.MODEL,'checkpoint')
    data,groups,summary=prompts(tokenizer)
    meta=layout(groups)
    need(summary==json.loads(Path('policies.json').read_bytes()),'prior prompts')
    need(meta==json.loads(Path('outside-layout.json').read_bytes()),'budget')
    old=json.loads(Path('languages-run/exit.json').read_bytes())
    probes=measure.keep(tokenizer)
    torch.set_grad_enabled(False)
    start=now()
    m=initialize()
    rt=session.setup(m,model,os.environ['LIFT'])
    serve=stream12.Run(m,model,rt)
    ready=now()
    full=session.stamp(m)
    need(full==old['anchor']['whole'] and rt.root==SITE,'base')
    first=serve.facts(probes)
    need(first['sha']==old['original'],'controls')
    ps.record(DST/'opening.json',dict(full=full,root=rt.root,facts=first,load=ready-start,
                    setup=now()-start,torch=torch.__version__,numpy=np.__version__))
    session.event('open',full=full)
    feats={}
    for tag,seqs in groups.items():
        session.stable(m,rt)
        feats[tag]=extract(m,seqs,meta[tag])
        raw=feats[tag].tobytes()
        with (DST/(tag+'.f32')).open('xb') as f:f.write(raw)
        session.event('hidden',tag=tag,n=len(seqs),sha=digest(raw))
    ps.record(DST/'work.json',meta)
    for precision in (3,32):
        r=fit_all(feats,data,precision)
        ps.record(DST/f'pc{precision}.json',r)
        session.event('control',precision=precision,sizes=[a['bytes'] for a in r['fits'].values()])
    session.stable(m,rt)
    last=serve.facts(probes)
    closed=session.stamp(m)
    need(closed==full and first['sha']==last['sha'] and first['raw_sha']==last['raw_sha'] and
         group_ops.anchors(rt.matrices)==SITE,'drift')
    ps.record(DST/'closing.json',dict(whole=closed,root=rt.root,facts=last,peak=ps.peak(),s=now()-start))
    session.event('closed',whole=closed)


if __name__=='__main__':
    run()
