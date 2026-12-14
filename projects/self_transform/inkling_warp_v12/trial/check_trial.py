"""Exercise every composed move and disabling rule on generated real grid words."""
import json, os
import numpy as np
import program12 as cl
from trial12 import GROUPS,ORDER,CHECKS,knock
import audit_trial as auditor


def check():
    rng=np.random.default_rng(91833)
    def tensor():
        x=rng.integers(-798457,798458,size=(32,3072)).astype('f4')/np.float32(cl.GRID)
        x[0,::109]=-.0
        x[1,::49]=1.e-19
        return x
    start={i:tensor() for i in (11,17,23)}
    rt=cl.Runtime(start,os.environ['LIFT'],mini=True)
    def packet(axis,layout,mode):
        n,m=cl.OPTIONS[layout]
        terms=[]
        for i in (11,17,23):
            a=rng.integers(-67,68,size=n,dtype=np.int8)
            b=rng.integers(-31,32,size=(m,5),dtype=np.int8)
            for j,on in enumerate(cl.enable(mode)):
                if not on:b[:,j]=0
            terms.append(cl.Step(i,axis,mode,2,layout,a.tobytes(),b.tobytes()))
        return cl.encode(terms)
    moves=cuts=0
    for group,(axis,layout) in GROUPS.items():
        for mode in ORDER:
            kind=cl.KINDS[mode]
            packs={task:packet(axis,layout,mode) for task in ('channel','state')}
            for raw in packs.values():
                for test in CHECKS[mode]:
                    assert knock(raw,test)==auditor.header(raw,group,kind,test)
                    cuts+=1
            seq=auditor.expected(group,kind,packs)
            steps=[]
            for name,encoded in seq:
                initial=rt.sha
                r=rt.move(encoded)
                steps.append(dict(source=initial,name=name,inputs=[cl.sha(p).hex() for p in encoded],**r))
                moves+=1
            log=json.loads(json.dumps(steps))
            states=auditor.verify_moves(log,rt.root,seq)
            assert states[kind+'-state']==states[kind+'-peel']
            for v in log:
                if v['name']==kind+'-peel':v['states']='00'*32
            try:auditor.verify_moves(log,rt.root,seq)
            except ValueError:pass
            else:raise AssertionError('accepted a wrong out-of-order state')
    print(f'{cuts} disabled/randomized programs and {moves} composed transitions passed. Corruptions rejected.')


if __name__=='__main__':check()
