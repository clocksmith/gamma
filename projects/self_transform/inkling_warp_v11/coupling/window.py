"""Exact terminal dependencies of one position in the last block of Inkling."""
from dataclasses import dataclass
import textwrap,time
import torch as t
from pair_map import MAT,need

def install(model):
    """Add a single optional observation, before the last projection."""
    src=model.src
    start=src.index('    def block(')
    end=src.index('    def hidden(',start)
    s=src[start:end]
    call='        attn=key@att("o_proj.linear.weight").T'
    need(s.count(call)==1,'unexpected base graph')
    s=s.replace(call,'''        if i==23 and self._read_last:
            assert msg is None
            self._local_state=(key.detach(),h.detach(),tuple(x.detach() for x in states))
'''+call)
    methods={}
    exec(compile(textwrap.dedent(s),'terminal_tap','exec'),vars(model),methods)
    class WithTap(model.Model):
        _read_last=False
        _local_state=None
        block=methods['block']
    return WithTap

def score(h,head):
    return -(30*(h@head.T/30).tanh()).diff().squeeze(-1)

def compare(a,b):
    diff=float((a.detach()-b.detach()).abs().max())
    need(t.equal(a>0,b>0) and diff<.001,f'score discrepancy {diff}')
    return diff

def apply(key,m,ab):
    z=key@m.layers[23][MAT].T
    if ab is not None:
        a,b=ab
        z=z+(key@a.T)@b.T
    return z

def mix_experts(api,m,states,a):
    w=m.layers[23]
    x=api.mix([*states,a],w['mlp_input.query'])[0]
    return m.moe(api.rms(x)*w['post_attention_layernorm.weight'],w,23)

def finish(api,m,states,x):
    z=api.rms(api.mix([*states,x],m.d['model.final_input.query'])[0])
    return z*m.d['model.norm.weight']

@dataclass
class Full:
    paths:object
    key:t.Tensor
    residual:t.Tensor
    states:tuple

    def scores(self,api,m,ab=None):
        w=m.layers[23]
        z=apply(self.key,m,ab)
        a=self.paths.conv(z,w['post_attention_convolution.conv1d.weight'])+self.residual
        experts=mix_experts(api,m,self.states,a)
        h=a+self.paths.conv(experts,w['post_mlp_convolution.conv1d.weight'])
        return score(finish(api,m,self.states,h)[self.paths.ends],m.head)

    def subset(self):
        p=self.paths
        j=t.tensor(p.ends,dtype=t.long)
        reversed_ids=[j]
        for _ in range(6):
            node,mask=p.prev[1]
            need(mask[j].bool().all(),'fewer than seven positions')
            j=node[j]
            reversed_ids.append(j)
        ids=t.stack(reversed_ids,dim=1)
        return Last(self.key[ids],self.residual[ids[:,:4]],tuple(s[ids[:,:4]] for s in self.states))

    def storage(self):
        return sum(x.numel()*x.element_size() for x in (self.key,self.residual,*self.states))

def convolution(x,weights,n):
    """Newest first. Each source is at most three positions back."""
    z=x[:,:n]
    for i in range(4):
        z=z+x[:,i:i+n]*weights[:,0,3-i]
    return z/(5**.5)

@dataclass
class Last:
    key:t.Tensor
    residual:t.Tensor
    states:tuple

    def storage(self):
        return sum(x.numel()*x.element_size() for x in (self.key,self.residual,*self.states))

    def scores(self,api,m,ab=None,vjp=False):
        w=m.layers[23]
        n,steps,width=self.key.shape
        need(steps==7 and self.residual.shape[:2]==(n,4),'window size')
        h=self.residual.size(-1)
        z=apply(self.key.reshape(n*steps,width),m,ab).reshape(n,steps,h).detach()
        with t.set_grad_enabled(vjp):
            z.requires_grad_(vjp)
            a=convolution(z,w['post_attention_convolution.conv1d.weight'],4)+self.residual
            experts=mix_experts(api,m,[s.reshape(n*4,h) for s in self.states],a.reshape(n*4,h))
            out=a[:,0]+convolution(experts.reshape(n,4,h),w['post_mlp_convolution.conv1d.weight'],1)[:,0]
            value=score(finish(api,m,[s[:,0] for s in self.states],out),m.head)
            if not vjp:return value.detach()
            # Every sample owns its own seven rows, even when inputs share a prefix.
            grad=t.autograd.grad(value.sum(),z)[0]
            need(t.isfinite(grad).all() and t.isfinite(value).all(),'bad terminal gradient')
            return value.detach(),grad.detach()

def join(samples):
    count=len(samples[0].states)
    need(all(len(x.states)==count for x in samples),'different prefix structures')
    return Last(t.cat([x.key for x in samples]),t.cat([x.residual for x in samples]),
                tuple(t.cat([x.states[j] for x in samples]) for j in range(count)))

def check_gradient(reference,margins,g,k,y):
    grad=(margins.double()-2*y.double()).to(g.dtype)/len(margins)
    predicted=(g*grad[:,None,None]).flatten(0,1).T@k.flatten(0,1)
    rel=float((predicted-reference).double().norm()/reference.double().norm())
    need(rel<.001,f'terminal gradient discrepancy {rel}')
    return rel

def capture(api,m,blocks,emit):
    start=time.monotonic()
    full=[]; local=[]; totals=[]; ys=[]
    mat=m.layers[23][MAT]
    for index,(rows,p) in enumerate(blocks):
        y=t.tensor([1 if r['gold']=='YES' else -1 for r in rows])
        ys.append(y)
        then=time.monotonic()
        m._read_last=True
        try:
            with t.set_grad_enabled(index==0):
                mat.requires_grad_(index==0)
                scores=p.margins(m,[])
                if index==0:
                    err=(scores-2*y).square().mean()*.5
                    grad=t.autograd.grad(err,mat)[0]
                scores=scores.detach()
            block=Full(p,*m._local_state)
        finally:
            mat.requires_grad_(False)
            m._read_last=False
            m._local_state=None
        all_scores=block.scores(api,m)
        need(t.equal(scores,all_scores),'full terminal score mismatch')
        part=block.subset()
        if index==0:
            ms,vjp=part.scores(api,m,vjp=True)
            rel=check_gradient(grad,ms,vjp,part.key,y)
            del grad
        else:
            ms=part.scores(api,m)
            rel=None
        delta=compare(scores,ms)
        full.append(block)
        local.append(part)
        totals.append(scores)
        emit('capture',batch=index,n=len(rows),nodes=len(p.ids),elapsed=time.monotonic()-then,
             score_error=delta,relative_gradient_error=rel)
    mini=join(local)
    combined=t.cat(totals)
    err=compare(combined,mini.scores(api,m))
    emit('cache',seconds=time.monotonic()-start,full_bytes=sum(x.storage() for x in full),
         reduced_bytes=mini.storage(),score_error=err,base=combined.tolist())
    return full,mini,t.cat(ys)
