"""Forced context on eight known functions. Store hashes, not the 200058-vectors."""
import json,sys,os,time
from pathlib import Path
import torch as t
import peft_session as ps
import stream12,learn_seq as session,group_ops as g
from run_functions import controls
from functions_data import supports
from read_cases import need,pin
from corpus import TK,digest
from intervene import read,sha,Virtual,Images,MAPS

ROOT=Path('functions-run')
HERE=Path('cue-run')
LABELS=('base','syntax','shots','teacher','rank4','q2','fwht','shift','real','cross',*MAPS.values())
NOW=time.perf_counter


def prompts(tok):
    encode=lambda s:tok.encode(s,add_special_tokens=False).ids
    need(encode(',')==[11] and encode(':')==[25],'punctuation ids')
    _,cases,metadata=supports(tok)
    need(metadata==read('functions.json'),'membership')
    stems={k:encode('fn '+k+'(a') for k in cases['base']}
    need(stems['paddle']==[3446,220,40733,7,64],'original disagreement')
    for k,z in stems.items():
        for c,j in ((',',11),(':',25)):
            need(encode('fn '+k+'(a'+c)==z+[j],'unstable token boundary')
    return cases,stems


def observed(label,stems):
    data=read(ROOT/(label+'.private'))
    grades=read(ROOT/(label+'-scored.json'))
    need(set(data)==set(stems) and read(ROOT/(label+'.json'))['work']['output_ids']==pin(data),'trace')
    out={}
    for k,z in stems.items():
        v=data[k]
        need(pin(v)==grades[k]['sha'],'observed output')
        out[k]=v[len(z)] if v[:len(z)]==z and len(v)>len(z) else None
    return out


def report(logits,keys,seen):
    need(logits.shape==(8,200058) and bool(t.isfinite(logits).all()),'vocabulary')
    out={}
    for k,row in zip(keys,logits,strict=True):
        v,ix=row.topk(3)
        out[k]=dict(top=ix.tolist(),scores=v.tolist(),gap=float(v[0])-float(v[1]),
            digest=sha(row.contiguous().numpy()),comma=float(row[11]),colon=float(row[25]),prior=seen.get(k))
    return out


def run():
    from run import model,root,tokenizer,initialize
    need(sys.argv[1:]==['--cue'] and t.get_num_threads()==6,'explicit')
    need(digest((root/'tokenizer.json').read_bytes())==TK and
         digest((root/'manifest.json').read_bytes())==g.PIN.hex(),'base')
    cases,stems=prompts(tokenizer)
    traces={k:observed(k,stems) for k in LABELS}
    ref=controls()[0]
    t.set_grad_enabled(False)
    start=NOW()
    m=initialize()
    rt=session.setup(m,model,os.environ['LIFT'])
    images=Images(ROOT,'geometry.json',os.environ['LIFT'])
    m.attention=Virtual(m,images)
    serve=stream12.Run(m,model,rt)
    full=session.stamp(m)
    need(full==ref['anchor']['whole']==read(ROOT/'closing.json')['whole'] and
         rt.root==read(ROOT/'closing.json')['root'],'startup')
    session.event('opening',whole=full,sites=rt.root,s=NOW()-start)
    stored={}
    for k in (*LABELS,'C','P','U'):
        session.stable(m,rt)
        need(g.anchors(rt.matrices)==rt.root,'ordinary entry')
        tick=NOW()
        hooks=()
        action={}
        x=m.attention
        x.receipt={}
        virtual=k in ('C','P','U')
        if virtual:x.variant=k
        elif k=='teacher':serve.attach_public('hemlang')
        elif k not in cases:
            hooks,action=session.serve_packet(rt,k,(ROOT/(k+'.bin')).read_bytes())
        subjects=cases.get(k,cases['base'])
        ids=[subjects[q]+stem for q,stem in stems.items()]
        try:
            logits=serve.full(ids,hooks)
        finally:
            x.variant=None
            serve.release()
            action.update(session.remove(rt))
        need(rt.root==g.anchors(rt.matrices),'ordinary return')
        if virtual:
            need(x.receipt=={i:v[k] for i,v in read('images.json').items()},'independent images')
        if k=='C':need(t.equal(logits,stored['sibling']),'virtual comparison')
        rows=report(logits,stems,traces.get(k,{}))
        stored[k]=logits
        elapsed=NOW()-tick
        result=dict(name=k,action=action,images=x.receipt,input=pin(ids),rows=rows,site=rt.root,seconds=elapsed)
        ps.record(HERE/(k+'.json'),result)
        session.event('context',arm=k,s=elapsed)
    # Promote before subtracting so that the prediction is not a fourth FP32 rounding.
    s,r,h,c=(stored[k].double() for k in MAPS.values())
    l0=r+h-s
    ps.record(HERE/'L0.json',dict(name='L0',rows=report(l0,stems,{})))
    need(t.equal(c,stored['C'].double()) and session.stamp(m)==full,'closing parity')
    session.stable(m,rt)
    ps.record(HERE/'close.json',dict(start=full,root=rt.root,stems=stems,labels=LABELS,elapsed=NOW()-start,peak=ps.peak()))
    session.event('closed',whole=full,s=NOW()-start)


if __name__=='__main__':run()
