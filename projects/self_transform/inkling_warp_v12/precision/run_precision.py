"""Record prefill, true model propagation, retention and free continuation."""
import os,sys,gc,json,time,weakref
from pathlib import Path
import torch as t
import stream12,measure,peft_session as ps,learn_seq as learn
from functions_data import supports
from read_cases import need,pin
from program12 import PIN,anchors
from corpus import TK,digest
from run_functions import controls
from live_menu import menu
from site_runtime import Sites
import precision_math as pm

OUT=Path('precision-run')
FIT=Path('functions-run')
NOW=time.perf_counter

def read(path):return json.loads(Path(path).read_bytes())


def compare(z,target):
    need(z.shape==target.shape and z.shape[1]==200058,'panel')
    v=dict(sha=pm.sha(z),top=z.argmax(1).tolist(),vs=pm.sha(target))
    v['errors']=[pm.stats(x.double()-y.double()) for x,y in zip(z,target,strict=True)]
    return v


def panel(serve,prompts,sense,facts):
    return dict(requests=serve.full(prompts),cue=serve.full([sense]),facts=serve.full(facts))


def analyze(values,target):
    records={name:compare(z,target[name]) for name,z in values.items()}
    records['facts'].update(yes=values['facts'][:,146946].tolist(),no=values['facts'][:,145914].tolist())
    records['cue'].update(comma=float(values['cue'][0,11]),colon=float(values['cue'][0,25]))
    return records


def examine(serve,rows,tag,contexts,target=None,free=False):
    start=NOW()
    raw=panel(serve,*contexts)
    answer=analyze(raw,target if target is not None else raw)
    if free:
        ids,work=serve.generate(rows,())
        ps.record(OUT/(tag+'.private'),ids)
        ps.record(OUT/(tag+'.json'),dict(arm=tag,work=work))
        anchor=read(OUT/(tag.split('-')[0]+'-target.private'))
        answer['generation']=work['output_ids']
        answer['agreement']={k:dict(same=sum(a==b for a,b in zip(row,anchor[k])),
            total=max(len(row),len(anchor[k])),compared=min(len(row),len(anchor[k]))) for k,row in ids.items()}
    answer['seconds']=NOW()-start
    learn.event('panel',tag=tag,seconds=answer['seconds'],free=free)
    return answer,raw


def reference(serve,rows,inputs,contexts,arm,packets,known):
    start=NOW()
    products,perturbed=pm.observe(serve.rt.matrices,inputs,arm,packets,known)
    charge=sum(a.nbytes for b in perturbed.values() for a in b.values())
    holders=[weakref.ref(a) for b in perturbed.values() for a in b.values()]
    learn.event('projection',tag=arm,bytes=charge,seconds=NOW()-start)
    results={}
    target=None
    for name in pm.VIRTUAL:
        with pm.tap(serve.read,alternate=perturbed.pop(name)):
            results[name],raw=examine(serve,rows,arm+'-'+name,contexts,target,name=='target')
            if name=='target':target=raw
    need(not perturbed,'controls live')
    return products,results,target,charge,holders


def run():
    from run import model,initialize,root,tokenizer
    begin=NOW()
    need(sys.argv[1:]==['--model'] and t.get_num_threads()==6,'contract')
    need(digest((root/'manifest.json').read_bytes())==PIN.hex() and digest((root/'tokenizer.json').read_bytes())==TK,'checkpoint')
    need(not Path('bank/test.csv').exists(),'test exposure')
    prior=[json.loads(s) for s in Path('precision/observed.jsonl').read_text().splitlines()]
    anchor=prior[0]
    known=prior[1:]
    need([v['domain'] for v in known]==list(range(4)),'previous measurements')
    _,cases,meta=supports(tokenizer)
    need(meta==read('functions.json'),'cases')
    rows=cases['base']
    prompts=[rows[k] for k in sorted(rows,key=lambda k:(len(rows[k]),k))]
    sense=rows['paddle']+tokenizer.encode('fn paddle(a',add_special_tokens=False).ids
    need(sense[-5:]==[3446,220,40733,7,64],'suffix')
    factual=[a[2] for a in measure.keep(tokenizer)]
    contexts=(prompts,sense,factual)
    packets=menu(FIT,'images.json')
    costs={k:dict(sha=digest(packets[k]),n=len(packets[k])) for k in ('A','Q')}
    need(all(costs[k]['sha']==anchor['packets'][k] for k in costs),'programs')
    old=read(FIT/'closing.json')
    check=controls()[0]
    t.set_grad_enabled(False)
    m=initialize()
    rt=learn.setup(m,model,os.environ['LIFT'])
    original=learn.stamp(m)
    need(rt.root==anchor['origin']==old['root'] and original==old['whole']==check['anchor']['whole'] and len(m.d)==822,'root')
    learn.event('model',seconds=NOW()-begin,root=rt.root,whole=original)
    serve=stream12.Run(m,model,rt)
    inputs=[]
    with pm.tap(serve.read,record=inputs):
        first=serve.full(prompts)
    start=panel(serve,*contexts)
    need(pm.sha(first)==pm.sha(start['requests']) and pin([pm.sha(start['facts'])])==check['original']==old['facts']['sha'],'unmodified')
    result=dict(model=original,n=len(m.d),root=rt.root,programs=costs,base=analyze(start,start),
                sequences=pin(contexts),torch=t.__version__,threads=t.get_num_threads(),
                live_bytes=sum(x.nbytes for x in rt.matrices.values()),captured_bytes=sum(x.nbytes for i,x in inputs))
    ps.record(OUT/'open.json',result)
    for arm in ('A','Q'):
        products,logs,target,charge,holders=reference(serve,rows,inputs,contexts,arm,packets,known)
        gc.collect()
        need(all(v() is None for v in holders) and anchors(rt.matrices)==rt.root,'reference release')
        ps.record(OUT/(arm+'-projection.json'),products)
        for mode,name in enumerate(pm.LABELS):
            state=Sites(rt.matrices,mode)
            need(state.current==rt.root,'starting image')
            teach=known[mode]['singles'][arm]
            move=state.move((packets[arm],))
            try:
                need(move==teach['install'],'register live')
                need(all(w.data_ptr()==state.data[k].ctypes.data for k,w in serve.read.layers.items()),'ownership')
                ys=pm.certify(state.data,inputs,products,name)
                report,_=examine(serve,rows,arm+'-'+name,contexts,target,name in ('s23','reverse'))
            finally:
                undo=state.move(())
                need(undo==teach['undo'] and state.current==rt.root,'undo')
            logs[name]=dict(**report,move=move,undo=undo,product_check=ys)
        ps.record(OUT/(arm+'-results.json'),dict(controls_peak_bytes=charge,panels=logs))
        del products,target,logs
    finish=panel(serve,*contexts)
    final=learn.stamp(m)
    learn.stable(m,rt)
    need(final==original and all(pm.sha(finish[k])==pm.sha(v) for k,v in start.items()),'whole return')
    ps.record(OUT/'close.json',dict(whole=final,root=anchors(rt.matrices),seconds=NOW()-begin,
              peak_kib=ps.peak(),base=analyze(finish,start)))
    learn.event('complete',seconds=NOW()-begin,whole=final)


if __name__=='__main__':run()
