"""One process, four readers, fixed order. Only token commitments leave the worker."""
from __future__ import annotations
import os,sys
from pathlib import Path
from shared import original as target_map
from mounted import bind,MODES,ORDERS,need,tick,torch,writer
from read_sites import boot,original,verify_target
from phase_session import data
from read_cases import pin
from product import sha
from learn_seq import event
import peft_session as ps

OUT=Path('head-session')


def emit(name,info):
    ps.record(OUT/(name+'.json'),info)
    event('head-write',name=name,digest=pin(info))


def run():
    from run import root,model,tokenizer
    need(sys.argv[1:]==['--serve'] and not torch.cuda.is_available() and torch.get_num_threads()==6,'CPU')
    torch.set_grad_enabled(False)
    start=tick()
    OUT.mkdir()
    req,keep=data(tokenizer)
    serve,scope=boot(root,model)
    p=bind(serve,target_map())
    for api in (p.reader,p.lib):need((api.readers(),api.wide16())==(6,512),'CPU paths')
    need(p.api.phase_lanes()==16 and p.api.team()==6 and not hasattr(p.api,'phase_test_row'),'writer')
    files={k:sha(Path(os.environ[k]).read_bytes()) for k in ('MASK_LIB','HYBRID_DOT','PRODUCT_LIB')}
    raw=Path('functions-run/q2.bin').read_bytes()
    need(len(raw)==4092,'q2')
    base=serve.facts(keep)
    p.stats()
    parity=serve.parity(keep)
    p.stats()
    emit('opening',dict(scope=scope,base=base,parity=parity,libraries=files,setup_ns=tick()-start))
    seals={}

    def ready():
        need(p.address==p.words.ctypes.data and not p.busy and not p.active and
             not hasattr(serve.m,'history') and not p.trace and p.claim is None,'unreleased')
        verify_target(serve.m,p.words)

    def execute(tag,measure):
        ready()
        model.guard(32)
        a=tick()
        p.prepare(tag,raw)
        b=tick()
        moves=[]
        if tag in MODES:moves.append(p.step(0))
        c=tick()
        if tag in MODES:moves.append(p.step(1))
        p.select()
        d=tick()
        if measure:out,work=serve.generate(req['base'],(),96)
        else:out,work=serve.facts(keep),None
        e=tick()
        p.stop()
        if tag in MODES:moves.append(p.step(0))
        f=tick()
        if tag in MODES:moves.append(p.step(-1))
        g=tick()
        trace=p.stats()
        detail=p.release()
        ready()
        need(writer.flat(p.words)==scope['live'],'BF16 hashes')
        h=tick()
        if measure:
            need(pin(out)==work['output_ids'] and trace['nodes']==work['nodes']+work['emitted']-8,'emission')
        return out,dict(method=tag,moves=moves,registration_ns=b-a,enter_ns=c-b,install_ns=d-c,
                        inference_ns=e-d,undo_ns=f-e,exit_ns=g-f,release_ns=h-g,
                        ready_ns=f-c,bf16_ns=g-b,cold_ns=h-a,storage=detail,
                        projection=trace,work=work)

    for j,order in enumerate(ORDERS):
        for tag in order:
            name=f'{j+1:02d}-{tag}'
            out,info=execute(tag,True)
            seals[name]=pin(out)
            ps.record(OUT/(name+'.private'),out)
            emit(name,info)
            del out,info
    for tag in ORDERS[0]:
        out,info=execute(tag,False)
        emit('facts-'+tag,dict(info,facts=out))
    ready()
    final=serve.facts(keep)
    p.stats()
    need(all(base[k]==final[k] for k in ('sha','raw_sha','yes','no','top')),'probes')
    stamp=original(serve.m,p.words)
    need(all(scope[k]==v for k,v in stamp.items()),'full model')
    emit('closing',dict(output=seals,stamp=stamp,final=final,elapsed_ns=tick()-start,peak_kib=ps.peak()))


if __name__=='__main__':run()
