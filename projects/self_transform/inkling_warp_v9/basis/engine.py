"""Read-only CPU graph, explicit local derivatives only for the two expert GEMMs."""
from pathlib import Path
import ctypes,hashlib,torch as t
assert t.get_num_threads()==6
t.manual_seed(34516)
src=Path('cpu.py').read_text()
assert hashlib.sha256(src.encode()).hexdigest()=='a97eed6e3bee787dc8ace9cc082d048de4ffb93e922fb47e375752eca5bbdccb'
src=src.replace('./expert.so','./fast.so')
prefix=src[:src.index('        def mat(a, up):')]
suffix=src[src.index('        both = mat(x.contiguous(), True)'):]
src=prefix+'''        def mat(a,up):
            pre = "mlp.experts." + ("gate_up_proj" if up else "down_proj")
            outer=w[pre+"_amax"]/w[pre+"_outer_scale_denominator"] if i<20 else fp8
            return Packed.apply(a,ids,w[pre],w[pre+"_scale"],outer,up,i<20)

'''+suffix
start=src.index('        attn = (heads *')
end=src.index('        a = conv(attn,',start)
src=src[:start]+'''        key=heads * (q @ att("o_proj.gate_proj.weight").T).sigmoid()
        attn=key@att("o_proj.linear.weight").T
        if i in (17,23):
            attn.requires_grad_(True)
            self.taps.append((i,key.detach(),attn))
'''+src[end:]
src=src.replace('            if s % 6 == 5:', '            if s==5:self.anchor=h.detach()\n            if s % 6 == 5:')
exec(compile(src,'packed_vjp','exec'),globals())
adj=ctypes.CDLL('./transpose.so').transpose
adj.argtypes=native.argtypes
adj.restype=None
checks={}
class Packed(t.autograd.Function):
    @staticmethod
    def forward(ctx,a,ids,w,s,outer,up,fp4):
        assert a.is_contiguous() and a.dtype==t.float32 and a.device.type=='cpu'
        y=t.empty(ids.numel(),2304)
        args=(ids,w,s,fp8,outer)
        ctx.save_for_backward(*args)
        ctx.info=(ids.numel(),a.shape[-1],2304,int(up),int(fp4))
        native(*[v.data_ptr() for v in (y,a,*args)],*ctx.info)
        tag=f'{fp4}-{up}'
        if tag not in checks:
            g=t.randn_like(y)
            z=transpose(g,args,ctx.info)
            lhs=(g.double()*y).sum()
            rhs=(a.double()*z).sum()
            checks[tag]=float((lhs-rhs).abs()/max(1,abs(rhs),abs(lhs)))
            assert checks[tag]<.001,checks
        return y
    @staticmethod
    def backward(ctx,g):
        return transpose(g.contiguous(),ctx.saved_tensors,ctx.info),None,None,None,None,None,None
def transpose(g,args,info):
    n,c,_,up,_=info
    out=t.zeros(n,c)
    adj(*[v.data_ptr() for v in (out,g,*args)],*info)
    return out.reshape(n//8,8,c).sum(1) if up else out
