"""Stage 1. Entire pinned PEFT products applied to every occurrence in a live model."""
from collections import Counter
from pathlib import Path
import json, math, time, sys, gc
import torch as t
import peft_session as ps
from public_data import roster,sites,read_public,digest
from corpus import require,source,pack,paths,pin,STOP

SCHEDULE=(('base',0,0.),('loop',6,1.),('agent',2,1.),('half',2,.5),('out',1,1.))
ROOT=Path('observed')
CLOCK=time.perf_counter


class Products:
    def __init__(self,m,shapes):
        self.m=m
        self.shapes=shapes
        self.overlay={}
        self.count=Counter()
        self.expected=Counter({k:3 if 6<=k[0]<=17 else 1 for k in shapes})

    def anchor(self):
        result={}
        for (i,name),size in sorted(self.shapes.items()):
            x=self.m.layers[i][name]
            require(self.m.d[f'model.layers.{i}.{name}'] is x,'alias')
            require(tuple(x.shape)==tuple(size) and x.dtype==t.float32,'base')
            result[f'{i}/{name}']=digest(ps.grid.bytes_of(x))
        return pin(result)

    def read(self,x,i,name):
        k=(i,name)
        y=x@self.m.layers[i][name].T
        if k in self.shapes:self.count[k]+=1
        if k in self.overlay:
            a,b=self.overlay[k]
            y.add_(((x@a.T)@b.T)*self.gain)
        return y

    def verify(self):
        require(self.count==self.expected and self.overlay.keys()<=self.shapes.keys(),'incomplete graph')
        return dict(calls=self.count.total(),active=sum(self.count[k] for k in self.overlay))


def layout(batch):
    from run import Paths
    seqs=[r[2] for r in batch]
    tree=Paths(seqs)
    indices=[]
    for r,end in zip(batch,tree.ends,strict=True):
        seq,loc=r[2:4]
        distance=tree.dist[end]
        lineage=t.where(distance>=0)[0]
        require(lineage.numel()==len(seq) and [tree.ids[j] for j in lineage.tolist()]==seq,'path')
        require(t.equal(distance[lineage],t.arange(len(seq)-1,-1,-1)),'depth')
        where=lineage[loc]
        for p,q in zip(loc,where.tolist(),strict=True):
            require(t.equal(t.where(tree.dist[q]>=0)[0],lineage[:p+1]),'causal')
            require(t.equal(tree.dist[q,lineage[:p+1]],t.arange(p,-1,-1)),'lag')
        indices.extend(where.tolist())
    return tree,indices


def forward(m,batch):
    from run import model
    model.guard(32)
    tree,index=layout(batch)
    targets=[v for r in batch for v in r[4]]
    require(len(targets)==len(index),'answers')
    m.active=[]
    m.dist=tree.dist
    m.conv=tree.conv
    if hasattr(m,'attention'):m.attention.count.clear()
    start=CLOCK()
    chosen=m.hidden(tree.ids)[index]
    mid=CLOCK()
    # Bounded vocabulary projection and hashes. No prefix includes a future answer.
    hashes=[]
    reports=[]
    for j in range(0,len(index),64):
        logits=m.logits(chosen[j:j+64]).contiguous()
        require(logits.shape[1]==200058 and bool(t.isfinite(logits).all()),'bad logits')
        hashes.append(digest(ps.grid.bytes_of(logits)))
        reports.extend(t.stack([logits.max(1).values,logits.argmax(1).float(),logits.logsumexp(1),
                       logits.gather(1,t.tensor(targets[j:j+64])[:,None])[:,0],logits[:,STOP],
                       logits[:,32],logits[:,33],logits[:,146946],logits[:,145914]],1).tolist())
        del logits
    end=CLOCK()
    counts=m.attention.verify() if hasattr(m,'attention') else {}
    info=dict(positions=len(index),nodes=len(tree.ids),tokens=tree.total,model_s=mid-start,
              head_s=end-mid,peak_kib=ps.peak(),sha=pin(hashes),**counts)
    rows=[]
    p=0
    for kind,name,ids,loc,ys in batch:
        scores=[]
        for y in ys:
            score,idx,lse,gold,stop,a,b,yes,no=reports[p];p+=1
            hit=(int(idx)==y)
            if kind=='code':
                # Keep the pinned problem and answer hash, not the reference tokens.
                scores.append([gold,lse,score,stop,hit,int(idx)==STOP])
            else:
                scores.append([a,b,int(idx)] if kind=='repair' else [yes,no,int(idx)])
        rows.append(dict(kind=kind,name=name,sha=pin([ids,loc,ys]),scores=scores))
    require(len(reports)==p,'batch')
    return info,rows


def keep(tok):
    from batches import message
    records=json.loads(Path('retain.json').read_bytes())
    result=[]
    for r in records:
        ids=tok.encode(message('Answer the factual question.',r['text'])).ids
        result.append(('retain',r['id'],ids,[len(ids)-1],tok.encode(r['gold']).ids))
    require(len(result)==16 and len(list(pack(result)))==1,'retention volume')
    return result


def execute(m,batches,tag,meta):
    complete=[]
    then=CLOCK()
    for i,batch in enumerate(batches):
        info,rows=forward(m,batch)
        complete.append(dict(batch=i,info=info,rows=rows))
        print(json.dumps(dict(tag=tag,batch=i,n=len(batches),elapsed=CLOCK()-then,**info)),flush=True)
    ps.record(ROOT/(tag+'.json'),dict(tag=tag,meta=meta,completed=complete,elapsed_s=CLOCK()-then))
    return complete[0]['info']['sha']


def main():
    require(sys.argv[1:]==['--public-factors'],'explicit public factors')
    from run import root,model,initialize
    content,docs,tok=source('data',root/'tokenizer.json')
    require(pin(content)==pin(json.loads(Path('panel12.json').read_bytes())),'inputs changed')
    batches=[keep(tok),*pack(paths(docs))]
    records=roster()
    inputs=json.loads((root/'manifest.json').read_bytes())['tensors']
    shapes={k:v for _,n,_ in SCHEDULE if n for k,v in sites(records[n-1][1]).items()}
    require(len(shapes)==120,'attention union')
    then=CLOCK()
    m=initialize()
    load_s=CLOCK()-then
    probe,pre=forward(m,batches[0])
    m.attention=Products(m,shapes)
    m.__class__=ps.install(model)
    root_hash=m.attention.anchor()
    ps.record(ROOT/'startup.json',dict(sha=root_hash,load_s=load_s,probe=probe,python=sys.version,
              torch=t.__version__,threads=t.get_num_threads(),control=pin(pre),panel=content['qualification']))
    for tag,n,strength in SCHEDULE:
        meta={'id':n,'strength':strength,'anchor':root_hash}
        if n:
            ident,record=records[n-1]
            fac,receipt=read_public(ident,record,inputs)
            require(set(fac)==set(sites(record)),'adapter sites')
            m.attention.overlay=fac
            m.attention.gain=strength*record['alpha']/record['rank']
            meta.update(name=ident['name'],revision=ident['commit'],file=receipt,gain=m.attention.gain)
        first=execute(m,batches,tag,meta)
        if not n:require(probe['sha']==first,'wrapper')
        if n:
            m.attention.overlay={}
            del fac
            gc.collect()
    finish,post=forward(m,batches[0])
    tail=m.attention.anchor()
    require(root_hash==tail and post==pre and probe['sha']==finish['sha'],'ending state')
    ps.record(ROOT/'finish.json',dict(sha=tail,probe=finish,control=pin(post),elapsed_s=CLOCK()-then))


if __name__=='__main__':main()
