"""One CPU Inkling. Run the tree-checked 100-move stream with real inference."""
from __future__ import annotations
import torch as t
import sys,gc,os,time,hashlib,json
from pathlib import Path
import stream12,measure,peft_session as ps
import learn_seq as learn
import live_menu as menu
import merge12 as merge
from functions_data import supports
from program12 import require,anchors,PIN
from read_cases import pin
from corpus import TK,digest
from learn_seq import NOW,event
from run_functions import controls

NANO=time.perf_counter_ns
FIT=Path('functions-run')
OUT=Path('inference-run')
def read(p):return json.loads(Path(p).read_bytes())


def linked(model,engine):
    for k,v in model.attention.layers.items():
        require(v.data_ptr()==engine.arrays[k].ctypes.data and
                model.d[f'model.layers.{k}.self_attn.o_proj.linear.weight'] is v and
                not v.requires_grad and v.grad is None,'ownership')


def unpack(tag):
    then=NANO()
    blob=(FIT/(tag+'.bin')).read_bytes()
    hooks=learn.unpack(tag,blob)
    return hooks,dict(ns=NANO()-then,disk=len(blob),
                      decoded=sum(v.nbytes for a,b in hooks[0].values() for v in (a,b)))


def generate(serve,label,tag,cases,hooks):
    # One complete greedy batch. Store private IDs elsewhere, never execute text.
    start=NOW()
    ids,work=serve.generate(cases,hooks)
    seconds=NOW()-start
    ps.record(OUT/(tag+'.private'),ids)
    ps.record(OUT/(tag+'.json'),dict(arm=tag,method=label,work=work,charge_s=seconds))
    event('batch',tag=tag,method=label,seconds=seconds,words=work['emitted'])
    return dict(label=label,tag=tag,s=seconds,output=work['output_ids'],first=work['first_logits'])


def probe(serve,seq,hooks):
    tick=NOW()
    z=serve.full([seq],hooks)
    elapsed=NOW()-tick
    require(z.shape==(1,200058),'sensor')
    return z,dict(digest=hashlib.sha256(memoryview(z.numpy()).cast('B')).hexdigest(),
            seconds=elapsed,top=int(z.argmax()),comma=float(z[0,11]),colon=float(z[0,25]))


def run():
    from run import tokenizer,model,initialize,root
    require(sys.argv[1:]==['--resident'] and t.get_num_threads()==6,'contract')
    require(digest((root/'manifest.json').read_bytes())==PIN.hex() and
            digest((root/'tokenizer.json').read_bytes())==TK,'checkpoint')
    require(not Path('bank/test.csv').exists(),'unexpected test data')
    _,cases,meta=supports(tokenizer)
    require(meta==read('functions.json'),'unchanged inputs')
    sense=cases['base']['paddle']+tokenizer.encode('fn paddle(a',add_special_tokens=False).ids
    require(sense[-5:]==[3446,220,40733,7,64],'suffix')
    reference=read(FIT/'closing.json')
    expected=read('inference/full.json')
    touched=measure.keep(tokenizer)
    ref=controls()[0]
    t.set_grad_enabled(False)
    begin=NOW()
    lib=os.environ['LIFT']
    m=initialize()
    rt=learn.setup(m,model,lib)
    loaded=NOW()
    origin=learn.stamp(m)
    require(rt.root==reference['root']==expected['base'] and
            origin==reference['whole']==ref['anchor']['whole'] and len(m.d)==822,'load')
    arrays=rt.matrices
    del rt
    event('loaded-model',whole=origin,s=NOW()-begin)
    tick=NOW()
    packets=menu.menu(FIT,'images.json')
    learn.write(OUT,'U',packets['U'])
    forecasts=menu.states(packets)
    costs={k:dict(bytes=len(v),sha=digest(v)) for k,v in packets.items()}
    info={k:merge.describe(packets[k]) for k in ('U','Q')}
    ready=NOW()
    roots,proof=menu.register(arrays,lib,forecasts)
    require(proof['base']==expected['base'] and proof['roots']==expected['roots'],'independent trees')
    for key in ('U','Q'):
        for site,z in proof['targets'][key].items():
            rec=expected['targets'][key][site]
            require([z[x] for x in ('moved','skipped','excluded','sha')]==
                    [rec[x] for x in ('moved','skipped','excluded','sha')],'independent additive images')
    registered=NOW()
    engine=merge.Runner(arrays,lib,roots)
    require(engine.vector==512 and len(engine.parts)==3,'registered backend')
    linked(m,engine)
    serve=stream12.Run(m,model,engine)
    prepared=NOW()
    qbranch,qload=unpack('q2')
    rank4,rload=unpack('rank4')
    start=serve.facts(touched)
    require(start['sha']==ref['original']==reference['facts']['sha'],'base retention vector')
    _,sensor=probe(serve,sense,())
    opening=dict(load_s=loaded-begin,all_s=NOW()-begin,packets_s=ready-tick,register_s=registered-ready,
                 engine_s=prepared-registered,bytes=sum(x.nbytes for x in arrays.values()),arms=costs,
                 deployment=info,leaves=sum(v.nbytes for v in engine.parts.values()),clock_ns=proof['ns'],
                 vector=engine.vector,trees=proof['roots'],targets=proof['targets'],root=proof['base'],
                 tensor_count=len(m.d),threads=t.get_num_threads(),torch=t.__version__,
                 whole=origin,inputs=pin(sense),tokens=len(sense),cue=sensor,facts=start,F=qload,rank4=rload)
    ps.record(OUT/'open.json',opening)
    event('ready',s=NOW()-begin,sha=sensor['digest'])
    # Ordinary non-editing alternatives share the same resident checkpoint.
    facts={'base':start}
    summary={}
    snapshots={'':sensor['digest']}
    def batch(name,tag,hooks):
        out=generate(serve,name,tag,cases['shots' if name=='shots' else 'base'],hooks)
        pair=[out['first'],out['output']]
        require(summary.setdefault(name,pair)==pair,'repeat generation')
        return out

    for name,hooks in (('base',()),('rank4',rank4),('shots',())):
        if hooks:facts[name]=serve.facts(touched,hooks)
        base=batch(name,'pre-'+name,hooks)
        require(read(FIT/(name+'.json'))['work']['output_ids']==base['output'],'reference')
    gc.collect()
    previous=''
    records=[]
    counters={}
    diag={}
    differences={}
    exact={}
    for number,(b,role,wanted) in enumerate(menu.schedule(),1):
        linked(m,engine)
        physical=wanted if wanted!='F' else ''
        name=wanted or 'base'
        rec=dict(n=number,block=b,role=role,start=previous,arm=wanted)
        require(engine.active==forecasts[previous] and engine.healthy,'previous')
        hooks=()
        if wanted!='F':
            tick=NANO()
            change=engine.move(forecasts[wanted])
            bound=NANO()-tick
            require(change['digest']==proof['roots'][wanted] and engine.healthy,'reference')
            rec.update(ns=bound,change=change)
        else:
            require(not previous and engine.sha==roots[()],'unmerged from root')
            tick=NANO()
            hooks=qbranch
            rec.update(ns=NANO()-tick,change=None)
        linked(m,engine)
        z,snap=probe(serve,sense,hooks)
        rec['cue']=snap
        require(snapshots.setdefault(wanted,snap['digest'])==snap['digest'],'repeated prediction')
        if wanted in ('Q','F') and wanted not in diag:
            diag[wanted]=z
            if len(diag)==2:
                tmp=(diag['Q']-diag['F']).double()
                differences=dict(changed=int((tmp!=0).sum()),max=float(tmp.abs().max()),
                                 rms=float(tmp.square().mean().sqrt()))
                del tmp
        if name not in facts:
            facts[name]=serve.facts(touched,hooks)
            event('facts',method=name,s=facts[name]['seconds'])
        counters[wanted]=counters.get(wanted,0)+1
        if (name not in summary or role=='time' or
            (wanted=='BC' and counters[wanted]==2)):
            rec['run']=batch(name,f'{number:03d}-{name}',hooks)
            baseline=menu.FIT.get(wanted)
            if wanted=='F':baseline='q2'
            if wanted=='U':baseline=None
            if wanted=='Q':baseline=None
            if baseline:
                exact[name]=rec['run']['output']==read(FIT/(baseline+'.json'))['work']['output_ids']
        if wanted=='F':
            tick=NANO()
            hooks=()
            rec['release_ns']=NANO()-tick
        records.append(rec)
        event('visit',**rec)
        previous=physical
    require(not engine.active and len(records)==105,'closing state')
    finish=NOW()
    flat=engine.final()
    closed=NOW()
    last=serve.facts(touched)
    end=learn.stamp(m)
    linked(m,engine)
    require(end==origin and flat==proof['base'] and last['sha']==start['sha'],'terminal parity')
    final=dict(whole=end,root=flat,tree=engine.sha,original=last,cost_s=closed-finish,anchors=facts,
               elapsed_s=NOW()-begin,peak_kib=ps.peak(),Q_vs_F=differences,comparisons=exact,
               repeats=summary,sensors=snapshots,operations=records)
    ps.record(OUT/'finish.json',final)
    event('verified',s=final['elapsed_s'],whole=end,site=flat)


if __name__=='__main__':run()
