"""Independent directional differences, discrete image equality and tile summation."""
import json, os
from pathlib import Path
import torch as t
import program12 as cl
from derivative import Schema
from test_grid import make


def sample(j,site,axis,mode,layout,height):
    g=t.Generator().manual_seed(471900+j)
    schema=Schema(site,axis,mode,(j%6),layout)
    init=schema.seeded(98)
    x=t.rand(init.shape,dtype=t.float64,generator=g)*218-109
    # Introduce exact ties, clip at neither boundary in the continuous check.
    x[0]=18.5
    x[-1]=-19.5
    b=t.randn(x.shape,generator=g,dtype=t.float64)
    b/=b.norm()
    task=cl.encode([schema.pack(x)])
    arr=make(812+j,site,height)
    resident=cl.Runtime({site:arr},os.environ['LIFT'],mini=True)
    orig=t.from_numpy(arr.copy())
    grad=t.randn(orig.shape,generator=g)*.45
    counts=resident.move([task])['counts'][site]
    omitted=schema.check(orig,x,t.from_numpy(arr))
    cl.require(omitted==counts[2],'coverage')
    dot=(grad.double()*t.from_numpy(arr)).sum()
    resident.move([])
    cl.require(resident.sha==resident.root,'restoration')
    discrete,d,m=schema.pull(t.from_numpy(arr),grad,x)
    cl.require(m==omitted and abs(discrete-float(dot))<1e-8,'forward loss')
    _,ref,_=schema.pull(orig,grad,x,False)
    h=.0005
    yp=schema.pull(orig,grad,x+h*b,False)[0]
    ym=schema.pull(orig,grad,x-h*b,False)[0]
    num=(yp-ym)/(2*h)
    analytic=float(ref@b)
    relative=abs(num-analytic)/max(1,abs(analytic))
    cl.require(relative<1e-5,'smooth derivative')
    noise=float((ref-d).norm()/ref.norm().clamp_min(1e-20))
    cl.require(0<ref.norm() and d.norm()>0,'zero derivative')
    return dict(site=site,axis=axis,mode=mode,layout=layout,rows=height,skipped=omitted,
                changed=counts[3],derivative=analytic,difference=num,normalized=relative,
                mismatch_relaxed=noise)


def main():
    t.set_grad_enabled(False)
    jobs=[(site,axis,mode,layout) for site in (17,43) for axis in range(3)
          for mode in range(5) for layout in (0,1)]
    rows=[sample(j,*cfg,101 if j%7==0 else 4) for j,cfg in enumerate(jobs)]
    print(json.dumps(dict(rows=rows,max_error=max(r['normalized'] for r in rows),
                          largest_gradient_difference=max(r['mismatch_relaxed'] for r in rows)),
                     indent=1,allow_nan=False))


if __name__=='__main__':main()
