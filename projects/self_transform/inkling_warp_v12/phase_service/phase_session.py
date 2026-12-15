"""Known Hemlock functions. Keep generated token streams private until scored."""
from pathlib import Path
import sys,os
from time import perf_counter_ns as tick
import torch as t
import writer
from attach_phase import Attached,read,stress
from reader import mount
from read_sites import boot,original,verify_target
from packets import decode_small
from read_cases import pin,need
from learn_seq import event
from functions_data import supports
from product import sha
import measure,peft_session as ps

OUT=Path('phase-session')
ORDER=('base','library','fused','idle','sibling','cross','real','shift','no-spin','no-wave','side','shots')


def data(tok):
    _,req,meta=supports(tok)
    need(meta==read('functions.json') and set(req['base'])==set(req['shots']) and len(req['base'])==8,'functions')
    return req,measure.keep(tok)


def emit(name,row):
    ps.record(OUT/(name+'.json'),row)
    event('written',name=name,digest=pin(row))


def run():
    from run import root,model,tokenizer
    need(sys.argv[1:]==['--serve'] and not t.cuda.is_available() and t.get_num_threads()==6,'CPU')
    t.set_grad_enabled(False)
    start=tick()
    OUT.mkdir()
    req,keep=data(tokenizer)
    serve,scope=boot(root,model)
    p=mount(serve)
    pointer=p.address
    for api in (p.grid,p.lib):need((api.readers(),api.wide16())==(6,512),'sample products')
    spec=writer.native()
    need(spec.team()==6 and spec.phase_lanes()==16,'writer threads')
    libraries={k:sha(Path(os.environ[k]).read_bytes()) for k in ('PRODUCT_LIB','DOT_GRID','MAP_LIB')}
    base=serve.facts(keep)
    base_trace=p.stats()
    parity=serve.parity(keep)
    p.stats()
    emit('opening',dict(scope=scope,base=base,baseline_product=base_trace,parity=parity,libraries=libraries,
                        setup_ns=tick()-start))
    epoch=scope['live']
    generated={}
    ledger={}
    traces=[]
    raw=Path('functions-run/q2.bin').read_bytes()
    setup=tick()
    lora=decode_small(raw)
    unpack_ns=tick()-setup
    stock=sum(x.nbytes for weights in lora.values() for x in weights)
    need(stock==64512,'decoded rank one')

    def boundary():
        need(pointer==p.words.ctypes.data==p.address and not p.busy and not p.active
                 and not hasattr(serve.m,'history') and not p.trace,'busy boundary')
        verify_target(serve.m,p.words)

    def perform(tag=None,owner=None,k=None,stage=None):
        boundary()
        model.guard(32)
        t0=tick()
        move=None
        if owner is not None:
            if k is not None:move=owner.move(k)
            p.activate(True)
        elif tag in ('library','fused'):p.activate(False,[lora],tag=='library')
        else:need(tag in ('base','shots'),'job')
        on=tick()-t0
        try:
            keys='shots' if tag=='shots' else 'base'
            if tag:
                need(ORDER[len(generated)]==tag,'order')
                before=tick()
                out,work=serve.generate(req[keys],(),96)
                generation=tick()-before
                tr=p.stats()
                need(work['output_ids']==pin(out) and tr['nodes']==work['nodes']+work['emitted']-8,'generation')
                generated[tag]=pin(out)
            facts=serve.facts(keep)
            seen=p.stats()
        finally:
            close=tick()
            p.activate()
            off=tick()-close
        boundary()
        record=dict(name=stage or tag,state=owner.state if owner else '',on_ns=on,off_ns=off,
                    move=move,facts=facts,probe=seen)
        traces.append(record)
        if tag:
            ps.record(OUT/(tag+'.private'),out)
            emit(tag,dict(record,work=work,generation_ns=generation,projection=tr))
        return facts

    for k in ORDER[:3]:perform(k)
    del lora,raw
    reg=Attached(p,'embedded')
    moves=stress(reg)
    emit('cycle',dict(entry=moves[0],changes=moves[1:]))
    perform('idle',reg)
    perform('sibling',reg,1)
    perform(None,reg,3,'AB')
    perform(None,reg,7,'ABC')
    bc=perform(None,reg,6,'BC-peeled')
    perform(None,reg,4,'C')
    idle=reg.move(0)
    direct=perform(None,reg,6,'BC-direct')
    need(all(bc[z]==direct[z] for z in ('sha','raw_sha','yes','no','top')),'BC facts')
    perform('cross',reg,2)
    perform('real',reg,4)
    ledger['embedded']=dict(idle=idle,exit=reg.move(-1),registration=reg.close())
    del reg
    need(writer.flat(p.words)==epoch,'BF16 exit one')
    reg=Attached(p,'controls')
    for tag,k in (('shift',1),('no-spin',2),('no-wave',4)):perform(tag,reg,k)
    ledger['controls']=dict(exit=reg.move(-1),registration=reg.close())
    del reg
    need(writer.flat(p.words)==epoch,'BF16 exit two')
    reg=Attached(p,'side')
    perform('side',reg,1)
    ledger['side']=dict(exit=reg.move(-1),registration=reg.close())
    del reg
    need(writer.flat(p.words)==epoch,'BF16 exit three')
    perform('shots')
    emit('probes',dict(history=traces,registry=ledger,lora_decode_ns=unpack_ns,lora_bytes=stock))
    boundary()
    final=serve.facts(keep)
    p.stats()
    need(all(base[z]==final[z] for z in ('sha','raw_sha','yes','no','top')),'factual return')
    final_hash=original(serve.m,p.words)
    need(all(scope[k]==v for k,v in final_hash.items()) and tuple(generated)==ORDER,'checkpoint return')
    emit('closing',dict(output=generated,final=final,stamp=final_hash,elapsed_ns=tick()-start,peak_kib=ps.peak()))


if __name__=='__main__':run()
