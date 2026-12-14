"""Before acquiring any public factors, exercise a complete 7M-coordinate site.

The numbers used here are generated. No task, publication or model is evaluated.
"""
from unittest.mock import patch
from pathlib import Path
from hashlib import sha256
import numpy as np
import torch as t
import measure_pivot as m
import audit_pivot as audit


def main():
    t.set_num_threads(1)
    t.use_deterministic_algorithms(True)
    t.set_grad_enabled(False)
    start=m.now()
    site=8
    j=1
    g=t.Generator().manual_seed(5518971)
    def draw(h,w):
        return (t.randn((h,w),generator=g)*.001).bfloat16()
    x=draw(2304,3072).float()*15.
    raw=m.sha(x.bfloat16().view(t.uint16))
    m.cx.PINS.clear()
    m.cx.PINS[site]=raw
    s=x.abs().amax(1,keepdim=True)/16384.
    q=(x/s+.5).floor().short()
    del x
    root=m.sha(q,s)
    ab=(draw(16,3072).float(),draw(2304,16).float())
    a,b=ab
    update=b.double()@a.double()
    key=m.key(site)
    sing=t.linalg.svdvals(t.linalg.qr(b.double(),mode='reduced').R@
                          t.linalg.qr(a.double().T,mode='reduced').R.T)
    digest=m.sha(update)
    release=dict(commit='1234567',alpha=16,rank=16,repo='test/generated',
                 singular={key:sing.tolist()},file_sha=digest)
    del update
    library={name:(m.DATA/(name+'.bin')).read_bytes() for name in ('twist','free')}
    checks={k:sha256(v).hexdigest() for k,v in library.items()}
    with patch.object(m,'read',return_value=release):
        out=m.measure(site,(q.numpy(),s.numpy(),root),j,release,{'model':{'sha256':digest}},ab,library,start)
    audit.score(out,site,j,release,{key:raw},checks)
    print('generated',len(out['arms']),'programs',2*len(out['arms']),'round trips',
          out['seconds'],'seconds','peak',out['peak'])
    for k,v in out['arms'].items():
        print(k,v['witness']['rank'],round(v['relative'],6),v['witness']['near_ties'])


if __name__=='__main__':main()
