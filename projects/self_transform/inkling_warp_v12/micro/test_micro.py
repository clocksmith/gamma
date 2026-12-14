"""Generated unit tests only. The deployment runner uses no such saved arrays."""
import os,json,tempfile
from pathlib import Path
import judge_micro as judge
import numpy as np
import torch as t
import program12 as cl
import micro_pair as op
import micro_fit as fit
import micro_lowrank as lr
from micro_pair import require,sha


def start():
    return {k:(t.randn(2304,4),t.arange(4,0,-1).float(),t.randn(4,3072),.07) for k in op.SITES}


def rejects(f):
    try:f()
    except (ValueError,OverflowError):return True
    raise AssertionError('bad packet accepted')


def check(path):
    def audit(label,packet):
        (path/(label+".bin")).write_bytes(packet)
        require(judge.parse(path,label)==sha(packet).hex(),"independent reader")
    t.manual_seed(123)
    t.set_num_threads(1)
    shape=start()
    root={}
    for k in op.SITES:
        a=t.randint(-300000,300000,(192,3072)).float()/2**23
        a[1,:5]=t.tensor([0.,-0.,.1,2.,-3.])
        root[k]=a.numpy()
    rt=op.Runtime(root,os.environ['LIFT'],mini=True)
    bound={}
    outputs={}
    for tag in op.PAIRS:
        l=fit.Fit(shape,tag)
        for k,x in l.param.items():x.uniform_(-63,63)
        note=l.compare(rt)
        outputs[tag]=note['entry']['states']
        pkt=l.packet()
        audit(tag,pkt)
        k=17
        require(len(pkt)==op.SIZE,'bytes')
        source=t.from_numpy(root[k][:49])
        g=t.randn_like(source)
        coef=l.param[k]
        direction=t.randn_like(coef)
        s=l.spec[k]
        oracle,grad,_=s.pull(source,g,coef,False)
        e=1e-4
        exact=float(grad@direction)
        fd=(s.pull(source,g,coef+direction*e,False)[0]-s.pull(source,g,coef-direction*e,False)[0])/(2*e)
        err=abs(fd-exact)/max(1e-6,abs(fd),abs(exact))
        require(err<1e-5 and abs(exact)>1e-6,'direction')
        bound[tag]=err
        if tag=='combined':
            for key,mode in op.DROP.items():
                q=op.ablate(pkt,mode)
                flag,steps=op.decode(q)
                audit(key,q)
                require(flag and all(x.mode==mode for x in steps),'removal')
                outputs[key]=rt.move([q])['states']
                rt.move([])
        bad=bytearray(pkt[:-32])
        bad[16]=9
        bad=bytes(bad)
        rejects(lambda:rt.move([bad+sha(bad)]))
        rejects(lambda:rt.move([pkt[:-1]]))
        rejects(lambda:rt.move([pkt,pkt]))
    require(len(outputs)==len(set(outputs.values()))==13,'duplicate image')
    # Force an overflow in the last projection, without editing the earlier arrays.
    words={k:np.zeros((3,3072),'f4') for k in op.SITES}
    words[23][2,0]=(2**24-1)/2**23
    rr=op.Runtime(words,os.environ['LIFT'],mini=True)
    steps=[op.Short(k,0,0,24,bytes([1])*24,bytes([0,0,0,4,0])*24) for k in op.SITES]
    rejects(lambda:rr.move([op.pack(steps)]))
    require(not rr.active and op.cl.anchors(words)==rr.root,'partial commit')
    for name in lr.CODES:
        l=lr.Adapter(shape,name)
        for j in range(3):
            l.opt.zero_grad(set_to_none=True)
            m=l.current()
            obj=sum((x*t.randn_like(x)).sum() for z in m.values() for x in z)
            obj.backward()
            require(all(bool(t.isfinite(v.grad).all()) and v.grad.norm()>0
                        for ab in l.param.values() for v in ab),'no gradient')
            l.opt.step()
            l.compare()
        pkt=l.packet()
        audit(name,pkt)
        require(len(pkt)==492,'adapter')
        rejects(lambda:lr.unpack(pkt[:-1]))
        v=pkt[:16]+b'\0\0'+pkt[18:-32]
        rejects(lambda:lr.unpack(v+sha(v)))
    require(rt.root==cl.anchors(rt.matrices),'return')
    print(json.dumps(dict(geometries=sorted(bound),images=len(outputs),gradient_error_below=1e-5,
              overflow='refused',restored=True,adapters=sorted(lr.CODES),bytes=492),sort_keys=True))


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:check(Path(d))
