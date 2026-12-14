"""Incremental extension of the pinned 48-step CPU graph. One cache per execution step."""
from pathlib import Path
import torch as t
from read_cases import need


def wire(api):
    import peft_session
    text=peft_session.block_source(api.src)
    start=text.index('    dist = self.dist')
    end=text.index('    key=heads *',start)
    old=text[start:end]
    sink='self.attention.read(q,i,"self_attn."+("sink_proj.weight"))'
    need(old.count(sink)==1 and old.count('self.attention.read')==1,'attention')
    hook=('    heads=self.history.mix(queries,keys,vals,bias,att(rel+"proj"),'+sink+')\n')
    text=text[:start]+hook+text[end:]
    methods={}
    exec(compile(text,'cache_attention','exec'),vars(api),methods)
    class Decode(api.Model):
        block=methods['block']
    return Decode


def direct(q,k,v,bias,proj,sink):
    n=len(q)
    dist=t.arange(n)[:,None]-t.arange(n)[None,:]
    scores=t.einsum('thd,shd->ths',q,k)/128**.5
    scores+=t.einsum('thd,dts->ths',bias,proj[:,dist.clamp(min=0)])
    scores.masked_fill_((dist<0)[:,None,:],-t.inf)
    probs=t.cat([scores,sink.unsqueeze(-1)],2).softmax(2)[:,:,:n]
    return t.einsum('ths,shd->thd',probs,v).reshape(n,-1)


def dense_conv(x,w,dynamic=None):
    y=x.clone()
    for i in range(min(len(x),4)):
        z=(w[:,0,3-i] if dynamic is None else w[i]+dynamic[i:,:,i].repeat_interleave(128,1))
        y[i:]+=x[:len(x)-i]*z
    return y/(5**.5 if dynamic is None else 3.)


class Cache:
    def __init__(self,count,maximum):
        need(0<count<=12 and 0<maximum<=1024,'window')
        self.n=count
        self.limit=maximum
        self.kv={}
        self.history={}
        self.length=t.zeros(count,dtype=t.long)
        self.grid=t.arange(maximum)
        self.rows=t.arange(count)
        self.select=None
        self.k=0
        self.c=0

    def bytes(self):
        return (sum(x.nbytes for x in self.kv.values())+
                sum(x.nbytes for x in self.history.values())+
                self.grid.nbytes+self.rows.nbytes+self.length.nbytes)

    def prefill(self,index,length):
        need(0<=index<self.n and self.length[index]==0 and 0<length<=self.limit,'prefix')
        self.select=index
        self.current=length
        self.length[index]=length
        self.k=self.c=0

    def step(self,rows):
        need(rows==sorted(set(rows)) and rows and min(rows)>=0 and max(rows)<self.n,'lanes')
        self.select=None
        self.live=t.tensor(rows)
        self.pos=self.length[self.live]
        need(int(self.pos.min())>0 and int(self.pos.max())<self.limit,'positions')
        self.current=int(self.pos.max())+1
        self.distance=self.pos[:,None]-self.grid[None,:self.current]
        self.length[self.live]+=1
        self.k=self.c=0

    def verify(self):
        need((self.k,self.c)==(48,192),'cache count')

    def conv(self,x,w,dynamic=None):
        c=self.c
        self.c+=1
        if self.select is not None:
            if c not in self.history:self.history[c]=x.new_zeros((self.n,3,x.shape[-1]))
            size=min(3,len(x))
            self.history[c][self.select,:size]=x[-size:].flip(0)
            return dense_conv(x,w,dynamic)
        h=self.history[c]
        recent=h[self.live]
        y=x.clone()
        for i in range(4):
            b=(w[:,0,3-i] if dynamic is None else w[i]+dynamic[:,:,i].repeat_interleave(128,1))
            y+=(x if i==0 else recent[:,i-1])*b
        h[self.live,1:]=recent[:,:2]
        h[self.live,0]=x
        return y/(5**.5 if dynamic is None else 3.)

    def mix(self,q,k,v,bias,proj,sink):
        s=self.k
        self.k+=1
        if self.select is not None:
            if s not in self.kv:
                self.kv[s]=k.new_zeros((2,self.n,8,self.limit,128))
            cache=self.kv[s]
            need(k.shape==(self.current,24,128),'shape')
            cache[0,self.select,:,:self.current]=k[:,::3].transpose(0,1)
            cache[1,self.select,:,:self.current]=v[:,::3].transpose(0,1)
            return direct(q,k,v,bias,proj,sink)
        kv=self.kv[s]
        n=len(q)
        h=self.current
        kv[0,self.live,:,self.pos]=k[:,::3]
        kv[1,self.live,:,self.pos]=v[:,::3]
        # Different lengths in one batch. Mask all padding before the softmax.
        # Reading unused storage is safe here because all cache tensors start at finite zero.
        old=kv[:,self.live,:,:h]
        scores=(q.view(n,8,3,128)@old[0].transpose(-1,-2)).view(n,24,h)/128**.5
        scores+=t.einsum("thd,dts->ths",bias,proj[:,self.distance.clamp(min=0)])
        scores.masked_fill_((self.distance<0)[:,None,:],-t.inf)
        prob=t.cat([scores,sink.unsqueeze(-1)],2).softmax(2)[:,:,:h]
        return (prob.reshape(n,8,3,h)@old[1]).reshape(n,3072)
