"""No model needed. Exercise all seven packed layouts and the new weighted VJP."""
from pathlib import Path
import json,os
import numpy as np
import torch as t
import torch.nn.functional as F
import program12 as cl
import vale_packet as op
import vale_fit as vf
import vale_move as vm
from decision_loss import Branches
from group_fit import INDEX
from program12 import require,sha

def invalid(f):
    try:f()
    except (ValueError,OverflowError):return
    raise AssertionError('accepted')

def tiny_loss():
    test=[dict(goal=[1,i,j,0],case=str(i)+str(j)) for i in (3,5) for j in (2,4)]
    keys=Branches(test)
    batch=test[:1]+test[-1:]
    z=t.randn(8,8,dtype=t.float64,requires_grad=True)
    y=t.tensor(batch[0]['goal']+batch[1]['goal'])
    plain=lambda x,r:(F.cross_entropy(x,r),int((x.argmax(1)==r).sum()))
    with t.enable_grad():
        fn=vf.objective('weighted',None,keys,batch,plain,y,{})
        a,_=fn(z)
        b=(F.cross_entropy(z,y,reduction='none')*z.new_tensor([1,32,32,1]*2)).sum()/132
        da=t.autograd.grad(a,z)[0]
        db=t.autograd.grad(b,z)[0]
        require(abs(float((a-b).detach()))<1.e-12 and float((da-db).abs().max())<1.e-12,'weighted VJP')


def compare(p,d,rt):
    meta=rt.move((p,))
    try:
        for k,m in rt.matrices.items():
            require(meta['counts'][k][3]==d[k]['moved'] and
                    sha(memoryview(m).cast('B')).hex()==d[k]['sha'],'independent movement')
    finally:rt.move(())
    return meta['states']


def check():
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.manual_seed(6721)
    tiny_loss()
    parts={k:(t.randn(op.H,4),None,None,None) for k in op.SITES}
    arrays={i:t.randint(-500000,500000,(op.H,op.W)).float().div_(cl.GRID).numpy() for i in op.SITES}
    for a in arrays.values():
        a[0,:6]=[0.,-0.,1/3,2.,-3.,2.**-40]
    rt=op.Runtime(arrays,os.environ['LIFT'])
    digests={}
    errors={}
    measured={}
    packets={}
    for name in op.ARMS:
        model=vf.Learner(parts,name)
        for k,x in model.param.items():x.uniform_(-47,47)
        wire=model.packet()
        require(op.encode(op.decode(wire))==wire and len(wire)==4092,'packet')
        packets[name]=wire
        traces={k:vm.energy(t.from_numpy(arrays[k]),model.spec[k],z) for k,z in model.param.items()}
        measured[name]=traces
        digests[name]=compare(wire,traces,rt)
        raw=t.from_numpy(arrays[17][:24])
        v=model.param[17]
        ds=t.randn_like(v)
        grad=t.randn_like(raw)
        s=model.spec[17]
        _,u,_=s.pull(raw,grad,v,False)
        eps=1.e-4
        lo=s.pull(raw,grad,v-eps*ds,False)[0]
        hi=s.pull(raw,grad,v+eps*ds,False)[0]
        slope=float(u@ds)
        alt=(hi-lo)/(2*eps)
        err=abs(slope-alt)/max(abs(slope),abs(alt),1.e-7)
        require(err<1e-5 and abs(alt)>1.e-7,'unrounded derivative')
        errors[name]=err
        for j in (0,16,17,18,19,1364,2712):
            data=bytearray(wire[:-32]);data[j]=255
            wrong=bytes(data)
            invalid(lambda:rt.move([wrong+sha(wrong)]))
        invalid(lambda:rt.move([wire[:-1]]))
        invalid(lambda:rt.move([bytearray(wire)]))
        invalid(lambda:rt.move([wire,wire]))
    for drop in op.DROPS:
        blob=op.remove(packets['both'],drop)
        digests[drop]=rt.move([blob])['states']
        rt.move(())
        rec=bytearray(blob[:-32]);rec[20+384+op.DROPS[drop][1][0]]=1
        invalid(lambda:rt.move([bytes(rec)+sha(rec)]))
    # Record-only check on the analytic norm match, using temporary synthetic test copies.
    blob,meta=vm.match({k:t.from_numpy(x) for k,x in arrays.items()},packets['shift'],measured['both'])
    copies={k:x.copy() for k,x in arrays.items()}
    digests['matched']=rt.move([blob])['states']
    for k,x in arrays.items():
        units=0
        for lo in range(0,len(x),48):
            q=((x[lo:lo+48].astype('f8')-copies[k][lo:lo+48])*cl.GRID).astype('i8')
            units+=int((q*q).sum())
        require(units==meta[k]['energy'],'movement scale')
    rt.move(())
    del copies
    require(len(set(digests.values()))==11,'distinct conditions')
    # Refuse at the last active address of the third site before making any stores.
    arr=arrays[23]
    arr[-1,-129]=(2**24-1)/cl.GRID
    arr[-1,-257]=0.
    rr=op.Runtime(arrays,os.environ['LIFT'])
    opbytes=bytes(288)+bytes([4])*96+bytes([1])*960
    bad=op.encode([op.Instruction(i,'shift',2,opbytes) for i in op.SITES])
    invalid(lambda:rr.move([bad]))
    require(cl.anchors(arrays)==rr.root and not rr.active,'torn install')
    print(json.dumps(dict(total=len(digests),states=digests,movement=meta,rejected=True,
                     maximum=max(errors.values()),loss=True),sort_keys=True,indent=1))

if __name__=='__main__':check()
