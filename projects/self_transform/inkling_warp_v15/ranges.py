"""Conditional likelihood over joint actions and ordered, nonoverlapping typed spans."""
from hashlib import sha256
from pathlib import Path
import json
import math
import sys

import torch as t
from desks import DESKS,inputs,key
from field_data import states

# Positions and labels come from the fitting partition alone.
ABSENT=-1.e5
L=4


def spans(row):
    words=row['text'].split()
    z=[]
    for i,q in enumerate(row['tags']):
        if q=='O':continue
        if q.startswith('B-'):z.append([i,i,q[2:]])
        else:
            assert z and z[-1][2]==q[2:] and z[-1][1]==i-1 and q.startswith('I-')
            z[-1][1]=i
    assert [[k,' '.join(words[i:j+1])] for i,j,k in z]==row['args'] and 1<=len(z)<=L
    return z


def packed(items,h,opt=None):
    lengths=t.tensor([len(r['text'].split()) for _,r in items])
    vec=[t.tensor(h[r['case']]) for _,r in items]
    assert all(len(x)==k+1 for x,k in zip(vec,lengths,strict=True))
    end=t.stack([x[0] for x in vec])
    words=t.cat([x[1:] for x in vec])
    if opt is None:opt=(end.mean(0),words.mean(0))
    norm=t.nn.functional.normalize
    end=norm(end-opt[0])
    words=norm(words-opt[1])
    row=t.repeat_interleave(t.arange(len(items)),lengths)
    action=t.cat([end,norm(t.zeros_like(end).index_add_(0,row,words))],1)/math.sqrt(2)
    # Store only valid span edges. The outside-neighbor contribution is zero at a boundary.
    i,j=t.triu_indices(max(lengths),max(lengths))
    k,m=t.where(j[None,:]<lengths[:,None])
    l,r=i[m],j[m]
    b=lengths.cumsum(0)-lengths
    return dict(words=words,action=action,n=lengths,b=b,k=k,l=l,r=r,
                start=b[k]+l,end=b[k]+r),opt


def edges(data,p):
    # Split the start, end, mean, left and right maps before assembling candidates.
    n=data['n']
    x=data['words']
    h=(x@p['read']).view(len(x),5,-1)
    a,b=data['start'],data['end']
    k,l,r=data['k'],data['l'],data['r']
    length=r-l+1
    val=h[a,0]+h[b,1]
    z=x.new_zeros((len(n),int(n.max())+1,h.size(-1)))
    z[:,1:][t.arange(1,z.size(1)).unsqueeze(0)<=n.unsqueeze(1)]=h[:,2]
    z=z.cumsum(1)
    val=val+(z[k,r+1]-z[k,l])/length.unsqueeze(1)
    val=val+h[(a-1).clamp(min=0),3]*(l>0).unsqueeze(1)
    val=val+h[(b+1).clamp(max=len(x)-1),4]*(r+1<n[k]).unsqueeze(1)
    val=val/math.sqrt(5)+.5*p['length'][(length-1).clamp(max=7)]+.5*p['bias']
    return (val[:,1:]+val[:,:1])/math.sqrt(2)


def score(data,p,actions,pairing):
    mask=actions>=0
    a=actions.clamp(min=0)
    act=(data['action']@p['choose']).gather(1,a).masked_fill(~mask,ABSENT)
    q=edges(data,p)
    edge=q[:,None,:]+pairing*p['bind'][a][data['k']]
    return act,edge


def grid(data,w):
    n=len(data['n'])
    m=int(max(data['n']))
    board=t.full((n,m,m,w.size(1)),ABSENT,dtype=w.dtype)
    board[data['k'],data['l'],data['r']]=w
    return board.permute(0,3,1,2)


def partition(act,board,amount):
    """Price every choice of positions exactly once, including skipped input words."""
    zero=t.zeros_like(board[:,:,0])
    v=zero
    z=[]
    for j in range(L):
        tail=t.logsumexp(v.unsqueeze(-1)+board,dim=-2)
        y=t.logcumsumexp(tail,dim=-1)
        z.append(y[:,:,-1])
        v=t.cat([zero[:,:,:1]+ABSENT,y[:,:,:-1]],dim=-1)
    return t.logsumexp((t.stack(z,dim=-1)+amount+act[:,:,None]).flatten(1),dim=-1)


def best(act,board,arg,amount,n):
    """Viterbi trace, including the best action. Inputs have one case."""
    allbest=None
    for a in range(len(act)):
        prior=[(0.,())]*(n+1)
        for c in range(L):
            layer=[(-math.inf,())]
            for j in range(n):
                v,path=max([layer[-1]]+[(prior[i][0]+board[a][i][j],
                              prior[i][1]+((i,j,arg[a][i][j]),)) for i in range(j+1)])
                layer.append((v,path))
            current=(layer[-1][0]+act[a]+amount[c],a,layer[-1][1])
            if allbest is None or current>allbest:allbest=current
            prior=layer
    return allbest


def labels(items,acts):
    return t.tensor([[acts.index(a) for a in DESKS[d].split()]+[-1]*(6-len(DESKS[d].split())) for d,_ in items])


def reference(items,data,fields):
    tag=[]
    count=[]
    loc={(k,l,r):i for i,(k,l,r) in enumerate(zip(*(data[q].tolist() for q in ('k','l','r')),strict=True))}
    for k,(d,row) in enumerate(items):
        a=DESKS[d].split().index(row['action'])
        spans0=spans(row)
        count.append((k,a,len(spans0)-1))
        for l,r,key0 in spans0:tag.append((loc[k,l,r],a,fields.index(key0)))
    return t.tensor(count).T,t.tensor(tag).T


def infer(data,items,p,keys,names,paired):
    actions=labels(items,keys)
    act,edge=score(data,p,actions,paired)
    val,role=edge.max(-1)
    table=grid(data,val).tolist()
    r=grid(data,role).tolist()
    amt=p['count'].tolist()
    ans=[]
    for i,(d,row) in enumerate(items):
        w=row['text'].split()
        titles=DESKS[d].split()
        v,a,z=best(act[i,:len(titles)].tolist(),table[i],r[i],amt,len(w))
        assert math.isfinite(v) and 1<=len(z)<=L
        args=[[names[j],' '.join(w[l:h+1])] for l,h,j in z]
        ans.append([titles[a],args])
    return ans


def shapes(n,m):
    assert n==32
    return {'read':(2304,5*(1+m)),'choose':(4608,n),'length':(8,1+m),
            'bias':(1+m,),'bind':(n,m),'count':(L,)}


def fit(train,data,centers,paired):
    keys=sorted({r['action'] for _,r in train})
    names=sorted({k for _,r in train for k,_ in r['args']})
    p={k:t.zeros(z,requires_grad=True) for k,z in shapes(len(keys),len(names)).items()}
    actions=labels(train,keys)
    (q,a,count),(edge,aa,tag)=reference(train,data,names)
    optimizer=t.optim.LBFGS(list(p.values()),lr=1.,max_iter=65,max_eval=100,
                          history_size=12,line_search_fn='strong_wolfe')
    calls=[]
    def step():
        optimizer.zero_grad(set_to_none=True)
        action,value=score(data,p,actions,paired)
        truth=action[q,a].sum()+p['count'][count].sum()+value[edge,aa,tag].sum()
        total=partition(action,grid(data,t.logsumexp(value,dim=-1)),p['count']).sum()
        nll=total-truth
        loss=nll+.005*sum(x.square().sum() for x in p.values())
        calls.append(round(nll.item()/len(train),6))
        assert math.isfinite(loss.item()) and calls[-1]>=-.0001
        loss.backward()
        assert all(t.isfinite(x.grad).all() for x in p.values())
        return loss
    optimizer.step(step)
    params=[*centers,*p.values()]
    program=json.dumps([keys,names,paired,DESKS],separators=(',',':')).encode()+b'\n'
    for x in params:program+=x.detach().numpy().astype('<f4').tobytes()
    info=dict(bytes=len(program),sha=sha256(program).hexdigest(),evaluations=len(calls),
              nll=[calls[0],calls[-1]])
    return program,dict(link=paired,**info)


def train(folder,hidden,output):
    items=[(d,r) for d,f,v,dev in inputs(folder) for r in f+v]
    assert len(items)==256
    x,mu=packed(items,states(folder,hidden))
    output.mkdir()
    plans=[]
    for paired in (0.,.5):
        program,info=fit(items,x,mu,paired)
        (output/info['sha']).write_bytes(program)
        plans.append(info)
    (output/'summary.json').write_text(json.dumps(plans))
    return plans


def decode(blob,info):
    assert sha256(blob).hexdigest()==info['sha'] and len(blob)==info['bytes']
    text,raw=blob.split(b'\n',1)
    keys,names,paired,catalog=json.loads(text)
    assert catalog==DESKS and paired==info['link'] and sys.byteorder=='little'
    vals=t.frombuffer(bytearray(raw),dtype=t.float32)
    assert t.isfinite(vals).all()
    def take(size):
        nonlocal vals
        k=math.prod(size)
        out,vals=vals[:k],vals[k:]
        return out.view(size)
    mu=take((2,2304))
    p={k:take(sz) for k,sz in shapes(len(keys),len(names)).items()}
    assert not len(vals)
    return mu,p,keys,names,paired


def run(folder,hidden,output):
    scores=[]
    test=[(d,r) for d,f,v,dev in inputs(folder) for r in dev]
    assert len(test)==128
    h=states(folder,hidden)
    for report in json.loads((output/'summary.json').read_bytes()):
        mu,p,keys,names,paired=decode((output/report['sha']).read_bytes(),report)
        z,_=packed(test,h,mu)
        pred=infer(z,test,p,keys,names,paired)
        rows=[]
        target={q['case']:q for q in json.loads((folder/'slot-judge.json').read_bytes())['dev']}
        for (d,x),(a,b) in zip(test,pred,strict=True):
            w=target[x['case']]
            ok=w['action']==a
            fields=w['args']==b
            assert 1<=len(b)<=4 and a in DESKS[d].split() and all(v in x['text'] for k,v in b)
            values=([v for k,v in b]==[v for k,v in w['args']])
            rows.append([key(x['case']),int(ok),int(fields),int(values),key([a,b])])
        scores.append(dict(**report,rows=rows))
    return scores


if __name__=='__main__':
    t.set_num_threads(1)
    assert t.get_num_threads()==1 and not t.cuda.is_initialized()
    operation={'train':train,'grade':run}[sys.argv[1]]
    print(json.dumps(operation(*map(Path,sys.argv[2:])),separators=(',',':'),sort_keys=True))
