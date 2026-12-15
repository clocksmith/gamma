"""Synthetic parity check for the separately instrumented worker path."""
import numpy as np
from bench import profile_api
from shared import native,need,writer,digest


def run():
    api=native()
    bench=profile_api(api)
    packets=writer.packets()
    roster=np.frombuffer(b''.join(packets),'i1').reshape(3,4092)
    x=np.full(writer.holder.owner.WORDS,0x3c00,'<u2')
    x[:,:,0]=0x8000
    x[:,:,1]=0
    x[:,:,256]=0x8001
    start=digest(x)
    for mode in (1,2):
        e=np.empty((3,2304),'i1')
        sin=np.empty((3,3,192),'<i2')
        record=np.empty((writer.LEAVES,3),'<u4')
        need(api.phase_check(x,mode,e,record,roster,sin)==0 and digest(x)==start,'preparation')
        side=offset=None
        if mode==1:
            off=np.r_[0,np.cumsum((record[:,1]+7)//8)].astype('<u4')
            v=np.zeros(int(off[-1]),'u1')
            side,offset=v.ctypes.data,off.ctypes.data
        out=np.empty((4,32),'u1')
        leaves=np.empty((3,72,32),'u1')
        table=np.zeros((7,8),'<u8')
        args=(x,roster,sin,mode)
        aux=(e,side,offset,len(v) if mode==1 else 0,leaves,out)
        need(not api.phase_change(*args,-1,7,*aux),'first')
        full=out.tobytes()
        need(not api.phase_change(*args,7,6,*aux),'peel')
        want=out.tobytes()
        need(full!=want,'nontrivial')
        for cached in ((False,True) if mode==1 else (False,)):
            need(not api.phase_change(*args,6,7,*aux) and out.tobytes()==full,'put back')
            p=None
            if cached:
                seals=np.frombuffer(digest(off)+digest(v),'u1')
                p=seals.ctypes.data
            need(not bench.trace_phase(*args,7,6,*aux,p,table.ctypes.data),'trace')
            need(out.tobytes()==want and table[:,2].sum()==216 and
                 (table[:api.team(),3]==5).all(),'profile mismatch')
        need(not api.phase_change(*args,6,-1,*aux) and digest(x)==start,'fixture restore')
    print('Five-step profile checked with cold and cached metadata.')


if __name__=='__main__':run()
