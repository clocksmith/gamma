"""Menu of learned CL12 programs and the two actual LoRA deployments in one process."""
from __future__ import annotations
import os,time,sys,gc,platform,json
from pathlib import Path
import numpy as np
import program12 as cl
import checked as f
import factor12
import backprop as bp
import live12 as live
from judge_service import judge
from source12 import need,pin,digest
from order12 import stream,COMMANDS,mapping,EVEN,ODD
from audit_trial import audit
from judge_retarget import measure

timer=time.perf_counter_ns
ROOT=Path('resident12')


def select():
    first=judge('trained','.')
    need(first==live.load('qualification.json'),'earlier decision')
    if first['admitted']:
        base='trained'
        study=Path('lift-split')
        report=audit(study,'.',base)
        admitted=first['admitted']
    else:
        base='centered'
        study=Path('focus-split')
        report=measure(study,'.','trained',base)
        admitted=judge(base,'.')['admitted']
    need(report==live.load(str(study)+'-verdict.json'),'paired review')
    need(admitted and admitted==live.load(study/'enrollment.json')['admitted'],'empty bank')
    return Path(base),study/'split',admitted


def memory(obj):
    return sum(x.nbytes for pair in obj.values() for x in pair)


def menu(base,lifts,eligible):
    t0=timer()
    pick=mapping(eligible)
    paths=[lifts/(mode+'-'+role+'.bin') for mode,role in pick]
    paired=[z.read_bytes() for z in paths]
    need(len(set(paired))==2 and all(len(b)==30012 for b in paired),'two distinct programs')
    data={k:[paired[ord(i)-65] for i in k] for k in COMMANDS}
    stop=timer()
    label={k:v.stem for k,v in zip('AB',paths,strict=True)}
    names={'paired':dict(labels=label,files=[dict(name=z.name,sha=digest(b),size=len(b)) for z,b in zip(paths,paired)],
                        prep_ns=stop-t0,live_bytes=sum(map(len,paired)))}
    table={'paired':data}
    for name in ('float','byte'):
        tick=timer()
        decoded=[]
        sizes=[]
        for task in eligible:
            part=base/(name+'-'+task+'.bin')
            blob=part.read_bytes()
            rec=factor12.unpack(blob)
            sizes.append(dict(name=part.name,sha=digest(blob),size=len(blob)))
            decoded.append(rec)
            del blob
        def hooks(seq):
            if not seq:return ()
            if len(decoded)==1:return (decoded[0],)
            return tuple(decoded[ord(i)-65] for i in seq)
        table[name]={k:hooks(k) for k in COMMANDS}
        names[name]=dict(files=sizes,prep_ns=timer()-tick,live_bytes=sum(memory(d) for d in decoded))
    return table,names


def fingerprints(s,packets,lifts,labels):
    """Use only scalar reversible execution for all target states, never a saved weight image."""
    before=timer()
    rt=s.rt
    need(not rt.active and rt.root==rt.sha,'starter')
    table={():f.independent_tree(rt.matrices)}
    info={'':dict(sha=rt.root,digest=table[()],ids=[])}
    seen={}
    for state in (*EVEN,*ODD):
        seq=packets[state]
        x=rt.move(seq)
        tree=f.independent_tree(rt.matrices)
        ids=f.flat_program(seq)
        need(table.setdefault(ids,tree)==tree,'target')
        meta=dict(sha=x['states'],digest=tree,ids=list(ids))
        need(info.setdefault(state,meta)==meta,'same reference')
        if len(state)==1 or (len(state)==2 and labels['A']!=labels['B'] and labels['B'].startswith('both-')):
            rec=labels[state] if len(state)==1 else ('both-joint' if state=='AB' else 'both-reverse')
            need(live.load(lifts/(rec+'.json'))['sha']==meta['sha'],'different trained state')
            seen[state]=rec
    need(not rt.active and rt.root==rt.sha and len(table)==5,'registration')
    return table,dict(oracle_ns=timer()-before,mapping=info,trained=seen)


def one(s,row,via=()):
    h,p,l=live.read_batch(s.m,[list(row.ids)],via)
    need(h.shape==(1,2304) and tuple(s.m.attention.calls)==bp.TRACE,'trace')
    return dict(logits=p['scores'][0],winner=p['winners'][0],cost=l,uses=s.m.attention.calls.copy())


def run():
    base,lifts,skills=select()
    development=live.load('manifest12.json')['parts']['dev']
    live.message('selection',base=str(base),trial=str(lifts),eligible=skills)
    s=live.Session(ROOT,compare=base)
    cases={r.idx:r for r in s.data['dev']}
    model=s.rt.matrices
    table,names=menu(base,lifts,skills)
    roots,targets=fingerprints(s,table['paired'],lifts,names['paired']['labels'])
    tick=timer()
    key=f.Checked(model,os.environ['LIFT'],roots,full_check=False)
    setup=timer()-tick
    need(key.orig==s.rt.root and all(x.ctypes.data==s.m.layers[k][bp.O].data_ptr()
        and s.m.layers[k][bp.O] is s.m.d[f'model.layers.{k}.'+bp.O] for k,x in key.arrays.items()),'live alias')
    info=dict(base=str(base),trial=str(lifts),admitted=skills,api=key.vector,platform=platform.machine(),
          root=key.orig,setup_ns=setup,roster=names,tree_bytes=sum(a.nbytes for a in key.parts.values()),
          match_bytes=len(roots)*32,id_bytes=sum(len(order)*32 for order in roots),
          model_bytes=sum(x.nbytes for x in model.values()),targets=targets,peak_kib=live.ps.peak())
    live.record(ROOT/'prepared.json',info)
    live.message('registered',ns=targets['oracle_ns'],setup=setup)
    gc.collect()
    current=''
    switches=0
    with (ROOT/'walks.jsonl').open('x') as streamfile:
        for index,arm,requests in stream(development):
            need(not current and key.healthy and not key.active,'order')
            steps=[]
            for label,row in requests:
                pred=timer()
                instruction=table[arm][label]
                if arm=='paired':
                    movement=key.move(instruction)
                    events=()
                    switches+=1
                else:
                    events=instruction
                    movement=None
                dispatch=timer()
                values=one(s,cases[row],events)
                done=timer()
                steps.append(dict(index=row,prev=current,command=label,movement=movement,
                         dispatch_ns=dispatch-pred,total_ns=done-pred,**values))
                current=label
            start=timer()
            back=cl.anchors(model)
            elapsed=timer()-start
            need(not current and key.healthy and not key.active and back==key.orig,'walk')
            line=dict(walk=index,arm=arm,steps=steps,anchor=back,after_ns=elapsed,peak_kib=live.ps.peak())
            streamfile.write(json.dumps(line,allow_nan=False)+'\n')
            streamfile.flush()
            live.message('walk',index=index,arm=arm,ms=sum(x['total_ns'] for x in steps)/1e6,
                         switches=switches)
    need(switches==100,'switch count')
    fresh=cases[development[0]['index']]
    repeat=[]
    for state in ('B','','A','AB','B','','B',''):
        stats=key.move(table['paired'][state])
        repeat.append(dict(state=state,move=stats,answer=one(s,fresh) if state=='B' else None))
    need(len({v['answer']['cost']['sha'] for v in repeat if v['answer']})==1,'remove and replay')
    live.record(ROOT/'post.json',dict(index=fresh.idx,repeat=repeat,end=key.final()))
    s.finish()


if __name__=='__main__':
    need(sys.argv[1:]==['--serve'],'explicit flag')
    run()
