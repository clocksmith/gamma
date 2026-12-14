"""Check complete binary16 arrays in one full CPU execution, including the recurrent loop."""
import collections,gc,hashlib,json,os,sys,time,weakref
from pathlib import Path
import torch as t
import numpy as np
import joint as j, storage as st, runtime
from project import label
from trial import cast_table
from live_inverse import regions,rss
from live_storage import resident,install,recover,verify
from loop_inputs import batch
from loop_live import observed,score_duo
import peft_session as ps
import public_data as data

OUT=Path('observed')
SITES=list(range(120))
KEYS=dict(zip(SITES,j.TAGS,strict=True))
def read(p):return json.loads(Path(p).read_bytes())
def save(name,info):ps.record(OUT/(name+'.json'),info)

class Store:
    def __init__(self,m,segment,pins):
        self.m=m
        self.q={}
        self.segment=segment
        for (i,w),p in zip(regions(segment,SITES),pins,strict=True):
            k=KEYS[i]
            layer,role=k
            tag=label(k)
            x=m.d[tag]
            j.require(p['name']==tag and x is m.layers[layer][role] and
                       x.dtype==t.float32 and w.shape==x.shape,'start')
            old=weakref.ref(x)
            for sl in j.core.tiles(len(w)):
                w[sl]=x[sl].numpy().astype('<f2').view('<u2')
            y=t.from_numpy(w.view('<f2'))
            self.q[k]=m.d[tag]=m.layers[layer][role]=y
            del x
            j.require(old() is None,'original array still present')
        self.base=verify(segment,SITES,pins,'base')

    def check(self,pins,field):
        for i,w in regions(self.segment,SITES):
            k=KEYS[i]
            x=self.q[k]
            j.require(x is self.m.d[label(k)] and x is self.m.layers[k[0]][k[1]]
               and x.data_ptr()==w.ctypes.data and x.dtype==t.float16 and x.is_contiguous(),'live alias')
        return verify(self.segment,SITES,pins,field)

    def release(self):
        for k in self.q:
            self.m.d.pop(label(k))
            self.m.layers[k[0]].pop(k[1])
        self.q.clear()

class Attention(ps.Attention):
    def read(self,x,i,name):
        key=(i,name)
        if key not in self.st.q:
            j.require(key not in self.overlay,'unknown site')
            return x@self.st.m.layers[i][name].T
        self.count[key]+=1
        w=self.st.q[key].float()
        self.peak=max(self.peak,w.nbytes)
        y=x@w.T
        del w
        if key in self.overlay:
            a,b=self.overlay[key]
            y.add_((x@a.T)@b.T)
        return y

def load_public(manifest,pins,source):
    start=time.perf_counter()
    pin,row=data.roster()[5]
    j.require(row['rank']==row['alpha']==32 and row['dtype']==['BF16'] and row['targets']==120,'adapter')
    factors,fp=data.read_public(pin,row,manifest)
    info=dict(repo=pin['name'],revision=pin['commit'],file=fp['model']['sha256'],
              file_bytes=fp['model']['bytes'],factor_bytes=sum((a.nbytes+b.nbytes)//2 for a,b in factors.values()))
    j.require(info==source,'numerical revision')
    inputs={}
    for i,key in KEYS.items():
        pair=tuple(x.bfloat16().view(t.uint16).numpy().copy(order='C') for x in factors[key])
        j.require(j.digest(*pair).hex()==pins[i]['adapter'],'published adapter')
        inputs[i]=pair
    return inputs,time.perf_counter()-start

def overlay(inputs):
    return {k:tuple(t.from_numpy(x).view(t.bfloat16).float() for x in inputs[i]) for i,k in KEYS.items()}

def workload(root,Paths,tokenizer):
    from batches import message,PIN
    j.require(j.digest((root/'tokenizer.json').read_bytes()).hex()==PIN,'tokenizer')
    requests=read('transcripts.json')
    expected=read('input.json')
    tokens=[batch(tokenizer,requests[a:a+2]) for a in range(0,len(requests),2)]
    j.require(expected['batches']==[dict(index=i,nodes=n,records=w)
              for i,(_,w,n) in enumerate(tokens)],'histories')
    seqs=[tokenizer.encode(message('Answer the factual question.',r['text'])).ids for r in read('retain.json')]
    j.require(j.digest(json.dumps(seqs).encode()).hex()==read('retention.json')['token_sha'],'retention')
    return Paths(seqs),tokens

def predictions(state,pins,condition,field,Paths,inputs,params=None,baseline=None):
    tree,tokens=inputs
    t0=time.perf_counter()
    before=state.check(pins,field)
    pre=time.perf_counter()
    weights=overlay(params) if params else {}
    op=time.perf_counter()
    prof=sum(a.nbytes+b.nbytes for a,b in weights.values())
    z,retain=ps.evaluate(state.m,tree,base=baseline,overlay=weights)
    end=time.perf_counter()
    blocks=[]
    for i,pair in enumerate(tokens):
        b=score_duo(state.m,Paths,weights,pair)
        blocks.append(b)
        ps.say('decision',condition,i+1,round(b['elapsed_s'],2))
    isolated=[]
    for pos in (0,len(tokens[0][1][0]['invocation'])):
        q,y=observed(state.m,Paths,weights,[tokens[0][0][pos]])
        isolated.append(dict(top=int(y[0].argmax()),time_s=q['elapsed_s']))
    j.require([v['top'] for v in isolated]==[a['argmax'][0] for a in blocks[0]['records']],'causal prefix')
    del weights
    finish=time.perf_counter()
    after=state.check(pins,field)
    j.require(before==after,'evaluation changed state')
    save(condition,dict(active=before,final=after,retention=retain,histories=blocks,isolated=isolated,
        fp32_factors=prof,setup_s=op-pre,query_s=finish-op,retention_s=end-op,
        history_s=sum(v['elapsed_s'] for v in blocks),wall_s=time.perf_counter()-t0,rss=rss()))
    return z,blocks[0]['sha']

def ordinary(state,pins,inputs,Paths,work):
    started=time.perf_counter()
    tensors=[(w,inputs[i]) for i,w in regions(state.segment,SITES)]
    initial=runtime.stamp(tensors)
    target=[v['ordinary'] for v in pins]
    active,stream,forward=runtime.write(tensors,initial,target,'external')
    j.require(stream is not None and len(stream)==430,'inverse width')
    deployed=time.perf_counter()
    z,_=predictions(state,pins,'merge','ordinary',Paths,work)
    first=time.perf_counter()
    restored,empty,reverse=runtime.write(tensors,active,[v['base'] for v in pins],'external',
        True,stream,[v['adapter'] for v in pins])
    j.require(restored==initial and empty is None and state.check(pins,'base')==state.base,'ordinary undo')
    save('external',dict(start=initial,active=active,restored=restored,index_size=len(stream),
                  install=forward,undo=reverse,install_s=deployed-started,undo_s=time.perf_counter()-first))
    return z

def run(m,api,segment,frozen,Paths,work,manifest,start):
    pins=frozen['sites']
    state=Store(m,segment,pins)
    m.attention=Attention(state)
    m.__class__=ps.install(api)
    config=st.configuration('learned/generators.bin',frozen['generator'])
    table=cast_table()
    loaded=time.perf_counter()
    save('entry',dict(root=state.base,weights=segment.size,setup_s=loaded-start,
             threads=t.get_num_threads(),torch=str(t.__version__),numpy=np.__version__,rss=rss()))
    base,ref=predictions(state,pins,'base','base',Paths,work)
    params,elapsed=load_public(manifest,pins,frozen['source'])
    save('fetch',dict(source=frozen['source'],elapsed_s=elapsed))
    teacher,_=predictions(state,pins,'unmerged','base',Paths,work,params=params,baseline=base)
    z=ordinary(state,pins,params,Paths,work)
    save('drift',dict(base=ps.summary(base,z),teacher=ps.summary(teacher,z)))
    del teacher
    high=0
    for arm in frozen['arms']:
        ps.say('start install',arm)
        forward=install(segment,SITES,pins,params,config,table,arm)
        j.require(not params,'leftover factors')
        del params
        save(arm+'-install',forward)
        predictions(state,pins,arm,arm,Paths,work,baseline=z)
        ps.say('start export',arm)
        params,back=recover(segment,SITES,frozen['generator'],arm,pins)
        high=max(high,back['reader']['rss'])
        save(arm+'-undo',back)
        j.require(state.base==verify(segment,SITES,pins,'base',params),'recovered')
    del params,z
    replay,report=ps.evaluate(state.m,work[0])
    first=score_duo(m,Paths,{},work[1][0])
    root=state.check(pins,'base')
    j.require(t.equal(replay,base) and first['sha']==ref and root==state.base,'logit replay')
    total=time.perf_counter()-start
    save('exit',dict(root=root,replay=report,pair=first,peak=rss(),child=high,combined=rss()+high,elapsed_s=total))
    j.require(total<6600 and rss()+high<55*1024**3,'allocation')
    state.release()
    del m.attention
    gc.collect()

def main():
    j.require(sys.argv[1:]==['--public-factors'],'public numerical data opt-in')
    start=time.perf_counter()
    frozen=read('eligible.json')
    j.require(len(frozen['arms'])==2 and frozen['arms'][-1]=='phase16','qualification')
    from run import initialize,root,Paths,model,tokenizer
    work=workload(root,Paths,tokenizer)
    manifest=read(root/'manifest.json')['tensors']
    m=initialize()
    with resident(SITES) as seg:
        run(m,model,seg,frozen,Paths,work,manifest,start)
if __name__=='__main__':main()
