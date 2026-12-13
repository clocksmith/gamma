import hashlib
from run import t, emit
weight='self_attn.o_proj.linear.weight'
def digest(*xs):
    h=hashlib.sha256()
    for x in xs:h.update(x.contiguous().numpy().tobytes())
    return h.hexdigest()
def set_precision(m,arm):
    for i in (17,23):
        w=m.layers[i][weight].half()
        assert t.isfinite(w).all() and tuple(w.shape)==(2304,3072)
        if arm=='fp16':
            m.layers[i][weight]=w.float()
            emit('fp16',site=i,sha=digest(w))
        elif arm=='q16':
            x=w.float()
            s=x.abs().amax(1,keepdim=True)/16384
            assert (s>0).all()
            q=(x/s+.5).floor().to(t.int16)
            m.layers[i][weight]=q.float()*s
            emit('q16',site=i,sha=digest(q,s))
        else:raise ValueError
