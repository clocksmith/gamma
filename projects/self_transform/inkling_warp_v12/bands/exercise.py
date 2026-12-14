"""Every supported BF16 source against both measured extremes and adversarial programs."""
import ctypes as c
import json
import numpy as np
from labels import gs,need,LIVE,bits
from measure_band import run,Q
from measure_codes import sample
from shake import mass
from owner import test_packet,menus
from directory import api,Bank


def admission():
    count=0
    for b in (1,3,7):
        z=c.c_uint32()
        for u in range(65536):
            got=api().scalar_direct(u<<16,b,c.byref(z))
            valid=((u&0x7fff)<<16)<=bits(19/32)
            need(bool(got)==valid and (not got or z.value==(u<<16)),'scalar')
            count+=int(got)
    return count


def illegal():
    m=menus()['learned']
    data=sample()
    seen=[]
    def bad(why,f):
        before=gs.anchors(data)
        try:f()
        except (ValueError,OverflowError):pass
        else:raise RuntimeError('invalid accepted '+why)
        need(gs.anchors(data)==before,'partial write')
        seen.append(why)
    bad('alias',lambda:Bank(data|{17:data[23]},m))
    for i,p in enumerate((m[:1],m[:2],m+(Q,),(m[0],m[1],m[0]),(m[0],m[1],m[2][:-1]),(Q[:-1],))):
        bad('shape'+str(i),lambda:Bank(data,p))
    a=Bank(data,m)
    for state in ('','AAAA','QQ','Q','ACB1','AAB',1,None):bad('order '+repr(state),lambda:a.move(state))
    a.move('AB')
    previous=a.labels
    a.labels=bytes([previous[0]^1])+previous[1:]
    bad('changed directory',lambda:a.move('BC'))
    a.labels=previous
    a.packets=m[::-1]
    bad('library mismatch',lambda:a.move('B'))
    a.packets=m
    data[11].view('u4')[0,0]^=1
    bad('stale weight',lambda:a.move('ABC'))
    data[11].view('u4')[0,0]^=1
    need(a.move('')['sha']==a.root,'after invalid')
    data[23].view('u4')[-1,-1]=0x7f800000
    bad('last word during registration',lambda:Bank(data,m))
    q=Bank(data,(Q,))
    bad('last word during install',lambda:q.move('Q'))
    need(not q.order and q.good,'refusal did not preserve state')
    return seen


def exercise():
    # Same-sense phase and shift add constructively across three calls.
    extreme=tuple(test_packet((-128,0,0,-128,-128,-127+i,5)) for i in range(3))
    data={i:mass(i) for i in gs.SITES}
    base=gs.anchors(data)
    a=Bank(data,extreme)
    need(sum(z[2] for z in a.report['counts'].values())>0,'three bits still worked')
    # Force an incorrectly narrow *range* into the raw ABI. The owner
    # blocks any directory tampering, so test the lower guard directly.
    from program12 import Program
    ops=Program([(gs.decode(packet)[-1],1) for packet in extreme])
    cmd=(c.c_int*3)(1,2,3)
    label=(c.c_uint8*24)(*([0x55]*24))
    counts=(c.c_int64*3)()
    x=data[23]
    need(api().apply_bands(x.ctypes.data,len(x),ops.operations,label,3,cmd,1,0,0,counts)==0
         and counts[0]>0 and gs.anchors(data)==base,'forced three')
    result=run(data,extreme)
    need(result['root']==base,'mass return')
    q=run(sample(),(Q,))
    return dict(n=len(LIVE)*12,checks=len(LIVE)*12*15,guarded=int(counts[0]),
                directory=a.report,root=base,hashes=[r['sha'] for r in result['path']],
                q=[r['sha'] for r in q['path']])


if __name__=='__main__':
    print(json.dumps(dict(scalar=admission(),refusals=illegal(),state=exercise()),sort_keys=True))
