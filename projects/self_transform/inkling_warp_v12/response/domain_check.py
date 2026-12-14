"""Independent grid membership on BF16 bits and verification of the pinned load."""
import struct,hashlib,json,sys
from pathlib import Path
import numpy as np

def validate(data,prior):
    root=hashlib.sha256(b"Inkling explicit FP32 grid 1\0")
    for site in [11,17,23]:
        target=prior["matrices"][str(site)]
        w=data[site]
        def need(p):
            if not p:raise ValueError(site)
        need(w.shape==(2304,3072) and w.dtype==np.float32)
        bits=w.view(np.uint32)
        need(np.all((bits & 65535)==0))
        root.update(struct.pack("<BII",site,2304,3072))
        root.update(memoryview(w).cast('B'))
        need(hashlib.sha256(memoryview(w).cast('B')).hexdigest()==target["word_sha"])
        # BF16 magnitude = (128+m) * 2**(exp-134) for exp > 0.
        # A normal value is an integer on the 2**-23 grid if 2**(111-exp)
        # divides (128+m), with no restriction for exp>=111.
        e=((bits>>23)&255).astype(np.int32)
        m=(bits>>16)&127
        low=(1<<np.clip(111-e,0,8))-1
        eligible=(bits==0)|((e>0)&(e<128)&(((m+128)&low)==0))
        exact=(w*8388608==np.trunc(w*8388608))&(np.abs(w)<2)&(bits!=0x80000000)
        need(np.array_equal(eligible,exact))
        need(int((~eligible).sum())==target["off"])
        for axis,k in enumerate([1,64,128]):
            q=eligible.reshape(2304,-1,2,k)
            valid=(q[:,:,0,:]&q[:,:,1,:])
            need(int(valid.sum())==target["axes"][axis]["eligible_pairs"])
            energy=0.
            for z in [0,1]:
                y=w.reshape(2304,-1,2,k)[:,:,z,:][~valid]
                energy+=float(np.square(y.astype(np.float64)).sum())
            need(abs(energy/target["energy"]-target["axes"][axis]["excluded_energy"])<=1e-13)
    if root.hexdigest()!=prior["sha"]:raise ValueError("startup mismatch")


if __name__=="__main__":
    import words12
    grid=words12.opening(sys.argv[1])
    validate(grid,json.loads(Path("domain.json").read_bytes()))
    print("Checked each original matrix hash, off-grid word, pair count and energy.")
