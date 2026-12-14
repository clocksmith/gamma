"""A virtual intervention never writes a live model weight. All ablations are fixed."""
from pathlib import Path
import os, math, hashlib, json
import numpy as np
import torch as t
import group_ops as g
import program12 as cl
import backprop as bp
from read_cases import need

TILE=96
GRID=1<<23
MAPS={'S':'no-both','R':'no-wave','H':'no-spin','C':'sibling'}
def read(p):
    return json.loads(Path(p).read_bytes())


def sha(x):
    return hashlib.sha256(memoryview(x).cast('B')).hexdigest()


def geometry(path):
    return {q['label'].split('.')[0]:{int(k):v['spectrum']['energy']
             for k,v in q['weights'].items()} for q in read(path)}


class Images:
    """A call materializes only the virtual output and a few source-sized row tiles."""
    def __init__(self,folder,geo,lib):
        self.kernel=cl.load_kernel(lib)
        self.steps={}
        for key,name in MAPS.items():
            packet=(folder/(name+'.bin')).read_bytes()
            self.steps[key]={s.site:cl.Program([(s,1)]) for s in g.decode(packet)}
        self.energy=geometry(geo)
        self.expected={int(i):x[0] for i,x in read(folder/'sibling-fit.json')['checks']['expected'].items()}

    def change(self,k,i,r,base):
        p=self.steps[k][i]
        # Keep the factor block at index 2304. Place these 96 row signs at the start.
        # The original expanded signs are read afresh for each call, including pass 2/3.
        factors=p.keep[0]
        head=factors[:TILE].copy()
        try:
            factors[:TILE]=factors[r:r+TILE]
            dst=base.copy(order='C')
            bad,invalid,_,_=p._call(self.kernel,dst,0,True)
            need(not bad and not invalid,'invalid counterfactual')
        finally:
            factors[:TILE]=head
        diff=(dst.astype('f8')-base)*GRID
        need(np.array_equal(diff,diff.astype('i8')),'fractional shift')
        return diff.astype('i8')

    def image(self,label,i,w):
        need(w.dtype==np.float32 and w.shape==(cl.H,cl.W) and w.flags.c_contiguous,'buffer')
        target=self.energy['sibling'][i]
        scale=math.sqrt(target/self.energy['no-both'][i]) if label=='U' else 1.
        out=np.empty_like(w)
        total=0
        count=0
        for r in range(0,len(w),TILE):
            source=w[r:r+TILE]
            def delta(k):return self.change(k,i,r,source)
            if label=='P':d=delta('R')+delta('H')-delta('S')
            elif label=='U':
                s=delta('S')
                d=np.sign(s)*np.floor(abs(s)*scale+.5).astype('i8')
            else:d=delta(label)
            tile=out[r:r+TILE]
            tile[:]=source
            active=d!=0
            codes=source[active].astype('f8')*GRID
            need(np.array_equal(codes,codes.astype('i8')),'moved outside lattice')
            dst=codes+d[active]
            need(abs(dst).max(initial=0)<cl.LIMIT,'virtual overflow')
            tile[active]=dst/GRID
            need(np.array_equal((tile.astype('f8')-source)*GRID,d),'image not exact')
            count+=int(np.count_nonzero(d))
            total+=int((d*d).sum())
        note=dict(sha=sha(out),energy=total,scale=scale,relative_norm=math.sqrt(total/target),changed=count)
        if label=='C':need(note['sha']==self.expected[i],'image of combined edit')
        if label in MAPS:need(total==self.energy[MAPS[label]][i],'different distance')
        if label=='U':need(abs(note['relative_norm']-1)<=.001,'movement mismatch')
        return out,note


class Virtual(bp.SiteCalls):
    def __init__(self,m,images):
        super().__init__(m)
        self.images=images
        self.variant=None
        self.receipt={}

    def read(self,x,i,name):
        if self.variant is None or name!=bp.O or i not in bp.SITES:
            return super().read(x,i,name)
        need(not self.overlays and self.taps is None and not t.is_grad_enabled(),'mixed intervention')
        self.calls.append(i)
        w=self.m.layers[i][name]
        trial,info=self.images.image(self.variant,i,w.detach().numpy())
        key=str(i)
        need(self.receipt.setdefault(key,info)==info,'recurrent image changed')
        return x@t.from_numpy(trial).T
