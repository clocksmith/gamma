"""No actual examples or model files. Compare independent outputs to the live writer."""
import torch as t, numpy as np
import independent_fields as i
import fixture,lattice

def compare():
    t.set_num_threads(1)
    def factors(m,n):
        return ((t.arange(m*n,dtype=t.float32).view(m,n)*7)%53-26)/256
    raw=(factors(4,3072).numpy().tobytes()+factors(2304,4).numpy().tobytes())*2
    checked=0
    for blob in [*fixture.data(),fixture.rank()]:
        real=lattice.decode(blob)
        for j,s in enumerate(i.SITES):
            code,scale=fixture.truth(s)
            op=i.packet(blob,j,raw if blob.startswith(b'I801') else None,scale.numpy())
            expected=t.empty((i.ROWS,i.COLS),dtype=t.int32)
            for lo,hi in lattice.sections():expected[lo:hi]=real[s].section(lo,hi)
            actual=i.materialize(code.numpy(),scale.numpy(),[op])
            new=(code.int()+expected).short()
            assert actual['codes']==lattice.sha(new,scale)
            assert actual['compute']==lattice.sha(new.float()*scale)
            assert actual['changed']==int(t.count_nonzero(expected))
            checked+=expected.numel()
    print('Reproduced',checked,'synthetic scalar updates')
if __name__=='__main__':compare()
