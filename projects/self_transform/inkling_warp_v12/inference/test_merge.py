"""Negative tests and 100 checks in 32-row projections, no live task data."""
import os,sys,struct,json
from pathlib import Path
import numpy as np
import program12 as p
from program12 import require
import live_menu as m
import merge12 as inc
from checked import independent_tree,flat_program
from test_engine import sample


def reseal(blob,offset,word):
    v=bytearray(blob[:-32])
    v[offset:offset+len(word)]=word
    return bytes(v)+p.sha(v)


def main(folder,images):
    lib=os.environ['LIFT']
    packets=m.menu(Path(folder),images)
    q,u=packets['Q'],packets['U']
    states=m.states(packets)
    data=sample()
    path=m.schedule()
    require(len(path)==105 and sum(z=='F' for _,_,z in path)==5,'schedule')
    roots,report=m.register(data,lib,states)
    engine=inc.Runner(data,lib,roots,small=True)
    base=p.anchors(data)
    def rejects(eng,state,err):
        source=p.anchors(data)
        when=eng.active
        try:eng.move(state)
        except err:pass
        else:raise RuntimeError('accepted bad record')
        require(eng.healthy and eng.active==when and source==p.anchors(data),'failed transaction')
    invalid=[(q[:-1],),(u[1:],),(u,q),(q,q),(q,packets['A']),(memoryview(q),),
             (reseal(u,16+780,bytes((23,))),),(reseal(u,16+1560+4,struct.pack('<d',float('nan'))),),
             (reseal(u,16+780+300,b'\xff'),),(reseal(q,16,struct.pack('<e',0.)),),
             (reseal(q,16+1348*2+770,struct.pack('<e',float('inf'))),),
             (reseal(q,16,struct.pack('<e',100.)),),(reseal(u,8,bytes(8)),),
             (reseal(q,4,bytes((0,))),),(reseal(q,0,b'Q120'),),
             (reseal(u,16+396,b'\x6a'),)]
    for state in invalid:rejects(engine,state,ValueError)
    history=[]
    for _,_,k in path:
        if k=='F':
            require(not engine.active and p.anchors(data)==base,'branch at root')
            continue
        hit=engine.move(states[k])
        require(hit['digest']==independent_tree(data)==report['roots'][k],'word parity')
        if k in ('U','Q'):rejects(engine,states['A'],ValueError)
        history.append(hit['digest'])
    require(engine.final()==base and len(history)==100,'return')
    # Unsafe only in the final site. Nothing can be written at earlier sites.
    data[23][-1,-1]=(p.LIMIT-1)/p.GRID
    high=dict(roots)
    high[()]=independent_tree(data)
    near=inc.Runner(data,lib,high,small=True)
    for v in (q,u):rejects(near,(v,),OverflowError)
    data[23][-1,-1]=np.float32('inf')
    try:inc.Runner(data,lib,high,small=True)
    except ValueError:pass
    else:raise RuntimeError('accepted infinite word')
    print(json.dumps(dict(states=len(states),moves=len(history),malformed=len(invalid),nonfinite=1,overflow=2,
                 evidence=history,methods=[inc.describe(k) for k in (q,u)]),indent=1,sort_keys=True))


if __name__=='__main__':main(*sys.argv[1:])
