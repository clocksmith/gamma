import json, os, sys, math, time, hashlib, resource
from pathlib import Path
import torch as t
from tokenizers import Tokenizer
import model
from model import Model
root=Path(os.environ['MODEL'])
tokenizer=Tokenizer.from_file(str(root/'tokenizer.json'))
t.set_grad_enabled(False)
sites=(11,17,23)
def data(n):return json.loads(Path(n+'.json').read_text())
def emit(event,**extra):
    print(json.dumps(dict(event=event,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,**extra),allow_nan=False),flush=True)
train=data('train')
prompts=data('prompts')
def encode(name,flags,shots):
    demos=''.join(f"{k.capitalize()} {r['flags']} -> {r['gold']}\n" for k in name.split('+') for r in train[k][:shots])
    text=f"<|message_system|><|content_text|>{prompts[name]}<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|><|content_text|>{demos}Case {flags}<|end_message|><|message_model|><|content_text|>"
    return tokenizer.encode(text).ids

class Paths:
    """Each unique prefix runs once. Convolutions use parent links."""
    def __init__(self,seqs):
        self.ids=[]; self.ends=[]; edges={};parent=[];depth=[]
        for seq in seqs:
            p=-1
            for i,v in enumerate(seq):
                key=(p,v)
                if key not in edges:
                    edges[key]=len(parent);parent.append(p);depth.append(i);self.ids.append(v)
                p=edges[key]
            self.ends.append(p)
        n=len(parent)
        self.dist=t.full((n,n),-1,dtype=t.long)
        for i in range(n):
            p=i
            while p>=0:
                self.dist[i,p]=depth[i]-depth[p]
                p=parent[p]
        self.prev=[]
        inds=t.arange(n)
        for _ in range(4):
            self.prev.append((inds.clamp(min=0),(inds>=0).float()[:,None]))
            inds=t.tensor(parent+[-1])[inds]
        assert max(depth)<512 and n<=900
        self.total=sum(map(len,seqs))
    def conv(self,x,w,dynamic=None):
        out=x
        for i,(idx,mask) in enumerate(self.prev):
            coef=w[:,0,3-i] if dynamic is None else w[i]+dynamic[:,:,i].repeat_interleave(128,1)
            out=out+x.index_select(0,idx)*(coef*mask)
        return out/(5**.5 if dynamic is None else 3.)
    def margins(self,m,active,plain=False):
        m.dist=self.dist
        m.active=active
        m.conv=model.conv if plain else self.conv
        h=m.hidden(self.ids)[self.ends]
        return -(30*(h@m.head.T/30).tanh()).diff().squeeze(-1)

def initialize():
    m=Model(root)
    m.head=m.d['lm_head.weight'][[146946,145914]].half().float()
    emit('loaded',mapped=m.mapped,threads=t.get_num_threads(),version=t.__version__)
    return m
def parity(m):
    name='intake'
    seqs=[encode(name,r['flags'],0) for r in train[name][:2]]
    shared=Paths(seqs).margins(m,[])
    solo=t.cat([Paths([q]).margins(m,[],True) for q in seqs])
    emit('parity',shared=shared.tolist(),solo=solo.tolist())
    assert t.isfinite(shared).all() and ((shared>0)==(solo>0)).all() and (shared-solo).abs().max()<=.10

def fit(m,name,seed):
    rows=train[name]
    p=Paths([encode(name,r['flags'],0) for r in rows])
    gold=t.tensor([1 if r['gold']=='YES' else -1 for r in rows])
    t.manual_seed(seed)
    params={i:((t.randn(4,3072)/math.sqrt(3072)).requires_grad_(),t.zeros(2304,4,requires_grad=True)) for i in sites}
    opt=t.optim.Adam([v for pair in params.values() for v in pair],lr=.0005,foreach=False)
    with t.enable_grad():
        for step in range(3):
            start=time.monotonic()
            opt.zero_grad()
            margin=p.margins(m,[params])
            loss=t.nn.functional.softplus(-gold*margin).mean()
            loss.backward()
            norms={i:[float(x.grad.norm()) for x in pair] for i,pair in params.items()}
            assert all(b>0 and (step==0 or a>0) for a,b in norms.values())
            opt.step()
            emit('update',task=name,step=step,grads=norms,loss=float(loss.detach()),correct=int((gold*margin>0).sum()),seconds=time.monotonic()-start,nodes=len(p.ids),tokens=p.total)
    payload=b''.join(v.detach().contiguous().numpy().tobytes() for pair in params.values() for v in pair)
    Path(name+'.f32').write_bytes(payload)
    emit('frozen',task=name,bytes=len(payload),sha=hashlib.sha256(payload).hexdigest())
def read(name):
    buf=t.from_file(name+'.f32',size=3*4*(3072+2304))
    return {i:(r[:4*3072].view(4,3072),r[4*3072:].view(2304,4)) for i,r in zip(sites,buf.view(3,-1))}
def evaluate(m):
    with open('predictions.jsonl','x') as f:
        for arm,shots in [('base',0),('rank4',0),('icl4',4),('icl8',8)]:
            for name,rows in data('validation').items():
                start=time.monotonic()
                active=[read(k) for k in name.split('+')] if arm=='rank4' else []
                seqs=[encode(name,x['flags'],shots) for x in rows]
                p=Paths(seqs)
                values=p.margins(m,active)
                assert t.isfinite(values).all()
                for r,v in zip(rows,values):
                    print(json.dumps(dict(id=r['id'],arm=arm,margin=float(v))),file=f,flush=True)
                emit('scored',task=name,arm=arm,nodes=len(p.ids),tokens=p.total,max_tokens=max(map(len,seqs)),seconds=time.monotonic()-start)

if __name__=='__main__':
    m=initialize()
    parity(m)
    for seed,name in enumerate(train,314):fit(m,name,seed)
    evaluate(m)
