"""Move only final-layer queries. Keep unrelated branches out of the calibration tape."""
from dataclasses import dataclass
import textwrap,time
import torch as t
import qr
from qr import require,SITE,WIDTH,OUTPUT
import window as tail

def alter(raw,x,setting):
    if setting is None:return raw
    mode,arg=setting
    if mode=='lora':
        a,b=arg
        return raw+(x@a.T)@b.T
    pairs=raw.reshape(len(raw),-1,2)
    r,i=pairs.unbind(-1)
    if mode=='angles':
        c,s=arg.cos(),arg.sin()
    elif mode=='activation':
        c=t.where(arg==0,257.,255.)/257
        s=arg.float()*(32./257)
    else:raise ValueError(mode)
    return t.stack((c*r-s*i,s*r+c*i),-1).flatten(1)

def install(api):
    src=api.src
    i=src.index('    def block(')
    code=src[i:src.index('    def hidden(',i)]
    formula='(q @ att("q_proj.linear.weight").T).view(n, 24, 128)'
    mark='        attn=key@att("o_proj.linear.weight").T'
    require(code.count(formula)==1 and code.count(mark)==1,'base source changed')
    code=code.replace(formula,'alter(q @ att("q_proj.linear.weight").T,q,self.q_setting if i==23 else None).view(n, 24, 128)')
    code=code.replace(mark,'''        if i==23 and self.observe_queries:
            assert msg is None
            self.context=(q.detach(),keys.detach(),vals.detach(),bias.detach(),sink.detach(),
                          h.detach(),tuple(z.detach() for z in states))
'''+mark)
    methods={}
    exec(compile(textwrap.dedent(code),'query_tap','exec'),dict(vars(api),alter=alter),methods)
    class QueryModel(api.Model):
        q_setting=None
        observe_queries=False
        context=None
        block=methods['block']
    return QueryModel

def qmm(m,x,setting):
    return alter(x@m.layers[23][SITE].T,x,setting)

def heads(api,m,proj,keys,values,bias,sink,gate):
    w=m.layers[23]
    z=api.l2(proj.reshape(-1,24,128)*w['self_attn.q_proj.norm.scale'])
    dots=t.einsum('thd,shd->ths',z,keys)/128**.5
    logits=dots+bias
    prob=t.cat((logits,sink.unsqueeze(2)),2).softmax(2)[:,:,:keys.size(0)]
    return t.einsum('ths,shd->thd',prob,values).reshape(-1,OUTPUT)*gate

def recent(p):
    j=t.tensor(p.ends,dtype=t.long)
    out=[j]
    for _ in range(6):
        parent,valid=p.prev[1]
        require(valid[j].bool().all(),'short context')
        j=parent[j]
        out.append(j)
    return t.stack(out,1)

@dataclass
class Branch:
    k:t.Tensor
    v:t.Tensor
    bias:t.Tensor
    sink:t.Tensor
    gate:t.Tensor
    def subset(self,idx):
        return Branch(self.k,self.v,self.bias[idx],self.sink[idx],self.gate[idx])
    def read(self,api,m,projected):
        return heads(api,m,projected,self.k,self.v,self.bias,self.sink,self.gate)

@dataclass
class Complete:
    p:object
    q:t.Tensor
    branch:Branch
    residual:t.Tensor
    states:tuple
    def score(self,api,m,setting):
        z=qmm(m,self.q,setting)
        key=self.branch.read(api,m,z)
        return tail.Full(self.p,key,self.residual,self.states).scores(api,m)
    def subset(self):
        ids=recent(self.p)
        return Partial(self.q[ids],[self.branch.subset(ids.flatten())],
                       self.residual[ids[:,:4]],tuple(x[ids[:,:4]] for x in self.states))
    def storage(self):
        # The model and its paths are counted separately.
        return sum(x.numel()*x.element_size() for x in
                   (self.q,self.residual,*self.states,*vars(self.branch).values()))

@dataclass
class Partial:
    q:t.Tensor
    branches:list
    residual:t.Tensor
    states:tuple
    def extra(self):
        # Exclude k and v which alias the complete cache.
        return sum(y.numel()*y.element_size() for y in (self.q,self.residual,*self.states))+sum(
            y.numel()*y.element_size() for b in self.branches for y in (b.bias,b.sink,b.gate))
    def scores(self,api,m,setting=None,grad=False):
        n=len(self.q)
        w=m.layers[23]
        projected=qmm(m,self.q.flatten(0,1),setting).detach()
        with t.set_grad_enabled(grad):
            projected.requires_grad_(grad)
            key=[];idx=0
            for b in self.branches:
                stop=idx+len(b.gate)
                key.append(b.read(api,m,projected[idx:stop]))
                idx=stop
            require(idx==n*7,'incorrect batch offsets')
            z=(t.cat(key)@w[tail.MAT].T).view(n,7,-1)
            a=self.residual+tail.convolution(z,w['post_attention_convolution.conv1d.weight'],4)
            cache=[x.flatten(0,1) for x in self.states]
            r=tail.mix_experts(api,m,cache,a.flatten(0,1)).reshape_as(a)
            y=a[:,0]+tail.convolution(r,w['post_mlp_convolution.conv1d.weight'],1)[:,0]
            v=tail.score(tail.finish(api,m,[state[:,0] for state in self.states],y),m.head)
            require(t.isfinite(v).all(),'nonfinite scores')
            if not grad:return v.detach()
            g=t.autograd.grad(v.sum(),projected)[0]
            require(t.isfinite(g).all(),'nonfinite derivative')
        return v.detach(),g.reshape(n,7,-1),projected.detach().reshape(n,7,-1)

def join(xs):
    n=len(xs[0].states)
    return Partial(t.cat([x.q for x in xs]),[b for x in xs for b in x.branches],t.cat([x.residual for x in xs]),
                   tuple(t.cat([x.states[j] for x in xs]) for j in range(n)))

def full_scores(api,m,cache,setting=None):
    return t.cat([obj.score(api,m,setting) for obj in cache])

def build(p,m):
    q,k,v,bias,sink,h,states=m.context
    w=m.layers[23]
    # The relative position term, sink and output gate use q before the edited projection.
    rel=w['self_attn.relative_position_bias.proj']
    gate=(q@w['self_attn.o_proj.gate_proj.weight'].T).sigmoid()
    b=t.einsum('thd,dts->ths',bias,rel[:,p.dist.clamp(min=0)])
    b.masked_fill_((p.dist<0)[:,None,:],-t.inf)
    return Complete(p,q,Branch(k,v,b,sink,gate),h,states)

def capture(api,m,train,emit):
    start=time.monotonic()
    y=[];all_blocks=[];short=[];values=[]
    w=m.layers[23][SITE]
    require(m.q_setting is None and not w.requires_grad,'active changes')
    for i,(rows,p) in enumerate(train):
        labels=t.tensor([1 if r['gold']=='YES' else -1 for r in rows])
        y.append(labels)
        m.observe_queries=True
        try:
            with t.set_grad_enabled(i==0):
                w.requires_grad_(i==0)
                fresh=p.margins(m,[])
                if i==0:
                    err=.5*(fresh-2*labels).square().mean()
                    g=t.autograd.grad(err,w)[0]
                fresh=fresh.detach()
            full=build(p,m)
        finally:
            m.observe_queries=False
            m.context=None
            w.requires_grad_(False)
        block_error=tail.compare(fresh,full.score(api,m,None))
        few=full.subset()
        rel=None
        if i==0:
            m0,steps,_=few.scores(api,m,grad=True)
            rel=tail.check_gradient(g,m0,steps,few.q,labels)
            del g
        else:m0=few.scores(api,m)
        err=tail.compare(fresh,m0)
        emit('tap',batch=i,count=len(rows),parent_nodes=len(p.ids),block_error=block_error,
             subset_error=err,grad_error=rel)
        all_blocks.append(full);short.append(few);values.append(fresh)
    compact=join(short)
    orig=t.cat(values)
    gap=tail.compare(orig,compact.scores(api,m))
    emit('cache',seconds=time.monotonic()-start,raw=orig.tolist(),
         full_bytes=sum(z.storage() for z in all_blocks),extra_bytes=compact.extra(),score_error=gap)
    return all_blocks,compact,t.cat(y)
