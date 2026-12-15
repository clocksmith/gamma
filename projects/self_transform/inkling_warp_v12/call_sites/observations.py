"""Passive measurements on the 48-call Inkling block schedule. No optimizer."""
from __future__ import annotations
import csv,gzip,hashlib,io,math
import torch as t

VISITS=(*range(6),*list(range(6,18))*3,*range(18,24))
POP=('nodes','prompt','predictions')
LIMIT=2*128**0.5
RANKS=(1,2,4,8,16,32)
SITES={
    'q_proj':('self_attn.q_proj.linear.weight',3072,2304),
    'k_proj':('self_attn.k_proj.linear.weight',1024,2304),
    'v_proj':('self_attn.v_proj.linear.weight',1024,2304),
    'o_proj':('self_attn.o_proj.linear.weight',2304,3072),
    'mlp.gate':('mlp.gate.weight',128,2304),
}


def need(v,message):
    if not v:raise ValueError(message)


def bytes_hash(x):
    return hashlib.sha256(memoryview(x.detach().contiguous().numpy()).cast('B')).hexdigest()


def collect(m):
    params={}
    for i in range(24):
        for name,(key,h,w) in SITES.items():
            q=m.layers[i][key]
            need(m.d[f'model.layers.{i}.'+key] is q and q.shape==(h,w) and
                 q.is_leaf and q.dtype==t.float32 and q.device.type=='cpu' and
                 not q.requires_grad and q.grad is None,('matrix',i,name,q.shape,q.dtype))
            params[i,name]=q
    need(len({x.data_ptr() for x in params.values()})==120,'tied leaves')
    return params


def populations(tree,cases):
    nodes=len(tree.ids)
    prefix=t.zeros(nodes,dtype=t.int64)
    pos=0
    for item in cases:
        start=tree.ends[pos]
        path=tree.dist[start]>=0
        need([tree.ids[j] for j in t.where(path)[0].tolist()]==item['ids'],'prompt multiplicity')
        prefix+=path
        pos+=len(item['goal'])
    pred=t.bincount(t.as_tensor(tree.ends,dtype=t.long),minlength=nodes)
    need(len(pred)==nodes and pred.sum().item()==pos==len(tree.ends) and
         prefix.sum().item()==sum(len(x['ids']) for x in cases),'populations')
    return t.stack([t.ones_like(prefix),prefix,pred]).double()


class Caps:
    """Record the actual FP32 clipping multiplier, before attention.
    Attributes are local to one forward pass. Never retain an activation graph.
    """
    def __init__(self):
        self.stats={}
        self.batches=0
        self.pop=t.zeros(3,dtype=t.float64)
        self.at=None

    def begin(self,weights):
        need(self.at is None and weights.ndim==2 and weights.size(0)==3 and
             weights.dtype==t.float64 and bool((weights>=0).all()),'population weights')
        self.at=0
        self.weights=weights
        self.pop+=weights.sum(1)
        self.select=[w.nonzero(as_tuple=True)[0] for w in weights]
        need(all(len(s) for s in self.select),'empty population')

    @t.no_grad()
    def observe(self,x,limit,y):
        need(self.at is not None and self.at<3*len(VISITS),'unexpected cap')
        step,sub=divmod(self.at,3)
        self.at+=1
        n=self.weights.shape[1]
        if sub==2:
            need(limit==8 and x.shape==(n,24,16),'relative position')
            return
        need(limit==LIMIT and x.shape==y.shape==(n,24,128) and x.dtype==t.float32,'Q/K shape')
        norms=x.norm(dim=-1,keepdim=True)
        factor=(limit/(norms+1.e-6)).clamp(max=1)
        need(t.equal(y,x*factor) and t.isfinite(norms).all().item(),'cap value')
        width=24
        kind='q' if sub==0 else 'k'
        if kind=='k':
            v=x.view(n,8,3,128)
            need(t.equal(v[:,:,0],v[:,:,1]) and t.equal(v[:,:,1],v[:,:,2]),'key replicas')
            width=8
            norms=norms[:,::3]
            factor=factor[:,::3]
        radius=norms.squeeze(2).double()
        affected=(factor.squeeze(2)<1).double()
        if (step,kind) not in self.stats:
            self.stats[step,kind]=[t.zeros((3,width),dtype=t.float64) for _ in range(3)]
        hits,total,maximum=self.stats[step,kind]
        hits.addmm_(self.weights,affected)
        total.addmm_(self.weights,radius)
        for j,idx in enumerate(self.select):
            maximum[j]=t.maximum(maximum[j],radius.index_select(0,idx).amax(0))

    def finish(self):
        need(self.at==3*len(VISITS),'all query, key and bias calls')
        self.at=None
        self.batches+=1
        del self.select,self.weights

    def measured(self,api,weights,forward):
        old=api.l2
        self.begin(weights)
        def measured_length(x,limit=LIMIT):
            y=old(x,limit)
            self.observe(x,limit,y)
            return y
        api.l2=measured_length
        try:
            result=forward()
            self.finish()
            return result
        finally:api.l2=old

    def report(self):
        need(self.at is None and len(self.stats)==96 and self.batches>0,'all caps')
        rows=[]
        for (visit,kind),(hits,total,maximum) in sorted(self.stats.items()):
            heads=hits.size(1)
            row=dict(step=visit,layer=VISITS[visit],kind=kind,heads=heads)
            for j,key in enumerate(POP):
                n=int(self.pop[j].item())
                row[key]=dict(positions=n,hits=[int(h) for h in hits[j].tolist()],
                              mean=(total[j]/n).tolist(),maximum=maximum[j].tolist())
            rows.append(row)
        return rows


def singular(g):
    """Stored spectrum describes the matrix after summing all uses, at a fixed parameter state."""
    need(g.device.type=='cpu' and g.ndim==2 and g.dtype==t.float32 and not g.requires_grad,'gradient')
    norm=float(t.linalg.vector_norm(g,dtype=t.float64))
    z=t.linalg.svdvals(g).double()
    values=z.tolist()
    need(len(values)==min(g.shape) and t.isfinite(z).all().item() and
         all(a>=b>=0 for a,b in zip(values,values[1:])),'SVD')
    reconstructed=math.hypot(*values)
    need((norm==0 and reconstructed==0) or (norm>0 and abs(norm-reconstructed)/norm<1.e-4),'spectrum')
    return dict(shape=list(g.shape),gradient_sha=bytes_hash(g),norm=norm,
                sv_norm=reconstructed,components=len(values)),values


class SpectrumFile:
    def __init__(self,path):
        self.path=path
        self.raw=path.open('xb')
        self.file=io.TextIOWrapper(gzip.GzipFile(filename='',mode='wb',fileobj=self.raw,compresslevel=6,mtime=0),
                                  encoding='utf-8',newline='')
        self.rows=csv.writer(self.file,lineterminator='\n')
        self.rows.writerow(('state','layer','site','index','singular_value'))

    def write(self,state,layer,site,values):
        # Nine significant digits suffice to round-trip an FP32 singular value.
        self.rows.writerows((state,layer,site,k+1,format(a,'.9g')) for k,a in enumerate(values))

    def close(self):
        self.file.close()
        self.raw.close()
        return hashlib.sha256(self.path.read_bytes()).hexdigest()
