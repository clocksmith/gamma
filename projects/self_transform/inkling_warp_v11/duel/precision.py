"""Canonical two-site FP16 -> Q16 reference. Strictly check both archived hashes."""
import hashlib
import torch as t
from batches import WEIGHT,SITES
FP16=('97a41bc4f38e33dcdfaee7315ff22a027e017d9809624f4b73f09f100be054c3',
      '51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8')
Q16=('cee4f01dbf7c62633aa26a1784b45be273148e83dad9cb7e40e18bd04c5c537f',
     '54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752')

def digest(*xs):
    h=hashlib.sha256()
    for x in xs:h.update(x.contiguous().numpy().tobytes())
    return h.hexdigest()
def quantize(w):
    scale=w.abs().amax(1,keepdim=True)/16384
    if not t.isfinite(w).all() or not (scale>0).all():raise ValueError('invalid matrix')
    return (w/scale+.5).floor().to(t.int16),scale
def set_precision(m,arm):
    from run import emit
    for j,i in enumerate(SITES):
        w=m.layers[i][WEIGHT].half()
        if arm=='fp16':
            sha=digest(w)
            if sha!=FP16[j]:raise ValueError('changed FP16 state')
            m.layers[i][WEIGHT]=w.float()
        elif arm=='q16':
            q,s=quantize(w.float())
            sha=digest(q,s)
            if sha!=Q16[j]:raise ValueError('changed Q16 state')
            m.layers[i][WEIGHT]=q.float()*s
        else:raise ValueError('precision')
        emit(arm,site=i,sha=sha)
