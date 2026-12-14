"""Extract all prompt-only features in one resident CPU process. No changed weights."""
from pathlib import Path
import numpy as np
import os,sys,json,re
import torch as t
import backprop as bp
import group_ops as gs
import learn_seq as ls
import peft_session as ps
from run_policy import SITE
from slot_data import TK,load,need,digest,pin,prompt
from learn_seq import event,NOW

HERE=Path('slot_calls')
OUT=Path('slots-out')


def groups(rows):
    for j in range(0,len(rows),16):yield rows[j:j+16]


def marks(item,tok):
    x=item['text']
    ids=item['ids']
    need(tok.encode(prompt(x)).ids==ids,'prompt')
    symbols=tok.encode(x)
    pos=[i for i in range(len(ids)) if ids[i:i+len(symbols.ids)]==symbols.ids]
    need(len(pos)==1,'text slot')
    ends={b:pos[0]+j for j,(a,b) in enumerate(symbols.offsets)}
    words=[ends[m.end()] for m in re.finditer(r'\S+',x)]
    need(words==sorted(set(words)) and len(words)==len(x.split()) and max(words)<len(ids)-1,'word positions')
    return words


def collect(rows,tok,m):
    from run import Paths
    keys=[]
    features=[]
    calls={}
    for row in rows:
        need(set(row).issuperset({'case','ids','text'}),'format')
        calls[row['case']]=marks(row,tok)
    for ix,batch in enumerate(groups(rows)):
        begin=NOW()
        p=Paths([r['ids'] for r in batch])
        choice=[]
        for row,j in zip(batch,p.ends,strict=True):
            path=t.where(p.dist[j]>=0)[0].tolist()
            need([p.ids[k] for k in path]==row['ids'],'span')
            choice.extend([j,*[path[k] for k in calls[row['case']]]])
        p.ends=choice
        raw=bp.features(m,p).contiguous().numpy()
        need(raw.shape==(len(choice),2304) and raw.dtype==np.float32 and np.isfinite(raw).all(),'features')
        v=digest(memoryview(raw).cast('B'))
        info=dict(keys=[r['case'] for r in batch],ids=pin([r['ids'] for r in batch]),sha=v,
                  seconds=NOW()-begin,nodes=len(p.ids),tokens=p.total,positions=len(raw))
        keys.append(info)
        features.append(raw)
        event('features',**info)
        m.conv=m.dist=None
    all_states=np.concatenate(features,axis=0)
    return all_states,dict(calls=calls,batches=keys,shape=list(all_states.shape),
                           sha=digest(memoryview(all_states).cast('B')),raw=all_states.nbytes)


def main():
    from run import root,model,initialize,tokenizer
    need(sys.argv[1:]==['--features'] and t.get_num_threads()==6,'recipe')
    need(TK==digest((root/'tokenizer.json').read_bytes()) and gs.PIN.hex()==digest((root/'manifest.json').read_bytes()),'model')
    need(not (HERE/'slot-judge.json').exists() and not (HERE/'fresh.json').exists(),'answers')
    x=load(HERE/'slot-inputs.json',HERE/'slot-layout.json')
    reference=json.loads(Path('policies-verdict.json').read_bytes())
    t.set_grad_enabled(False)
    start=NOW()
    m=initialize()
    rt=ls.setup(m,model,os.environ['LIFT'])
    first=ls.stamp(m)
    need(first==reference['whole'] and rt.root==SITE,'original')
    with (OUT/'features.f32').open('xb') as stream:
        records={}
        for key in ('fit','dev'):
            y,records[key]=collect(x[key],tokenizer,m)
            stream.write(memoryview(y).cast('B'))
            del y
    ls.stable(m,rt)
    final=ls.stamp(m)
    need(first==final and gs.anchors(rt.matrices)==SITE,'changed weights')
    ps.record(OUT/'features.json',dict(inputs=pin(x),batches=records,root=SITE,start=first,end=final,peak=ps.peak(),elapsed=NOW()-start))
    event('complete',s=NOW()-start,full=final)


if __name__=='__main__':main()
