"""Independent FP32 active images and all-order feasibility, using scalar enumeration."""
import json,hashlib,sys
from pathlib import Path
import numpy as np
from labels import G,gs,need,rendered,HOME
from owner import PATH,ORDERS,menus,library
from directory import Bank
from oracle import Relevant
from handoff import receive
import expect as ex
import cells_range as cr

HERE=Path(__file__).resolve().parent
ARCHIVE=HERE.parent/'carry'
Q=(HERE.parent/'generation/functions-run/q2.bin').read_bytes()


def choose(source,ops):
    f=Relevant(source,ops)
    allowed=np.ones((3,96),bool)
    ids=(f.cols[:,0]//768)*24+(f.cols[:,0]%128)*24//128
    tables={}
    for j,width in enumerate((1,3,7)):
        n,r=cr.enum(width)[1][f.src].transpose(2,0,1)
        path={'':n}
        tables[width]=dict(path=path,r=r)
        for label in ORDERS:
            center=path[label]=f.apply(path[label[:-1]],label[-1])
            bad=(~cr.good(width,center,r)).any(axis=1)
            allowed[j,ids[bad]]=False
    need(allowed[0].all(),'one-bit bound')
    band=2-allowed[::-1].argmax(axis=0)
    code=int(sum(int(v)<<(2*i) for i,v in enumerate(band))).to_bytes(24,'little')
    widths=np.array([1,3,7])[band[ids]]
    truth={'':f.ideal}
    error=0.
    worst=0.
    target={}
    for state in ORDERS:
        goal=truth[state]=f.apply(truth[state[:-1]],state[-1])
        y=target[state]=np.zeros_like(f.src)
        for b,vals in tables.items():
            loc=widths==b
            y[loc]=rendered(vals['path'][state][loc],vals['r'][loc],np.full(vals['r'][loc].shape,b,dtype=int))
        diff=y.view('f4')-(f.raw.astype('f8')+(goal-f.ideal)/G)
        error+=float((diff*diff).sum())
        worst=max(worst,float(np.abs(diff).max(initial=0.)))
    totals=[len(f.rows),int((f.initial!=0).sum())]+[int((band==i).sum()) for i in range(3)]
    return code,totals,dict(squared=error,max_abs=worst),f,target


def expected(x,ops):
    code,counters,motion,f,target=choose(x,ops)
    hashes={k:hashlib.sha256() for k in ORDERS}
    counts={k:0 for k in ORDERS}
    for lo in range(0,len(x),48):
        block=x[lo:lo+48]
        raw=block.view('u4')
        left,right=np.searchsorted(f.rows,[lo,lo+len(block)])
        index=(f.rows[left:right,None]-lo,f.cols[left:right])
        ok=np.ones(raw.shape,dtype=bool)
        def push(key,prior):
            for tag,op in zip('ABC',ops):
                if tag in key:continue
                name=key+tag
                z=prior.copy()
                ex.group(z,ok,op,lo)
                out=(z/G).astype('f4').view('u4')
                out.reshape(len(z),8,3,128)[:,:,2]=raw.reshape(len(z),8,3,128)[:,:,2]
                out[index]=target[name][left:right]
                hashes[name].update(memoryview(out).cast('B'))
                counts[name]+=int(np.sum(out!=raw))
                if len(name)<3:push(name,z)
        push('',np.floor(block.astype('f8')*G+.5).astype('i8'))
    return dict(label=code.hex(),counts=counters,error=motion,outputs={
        k:[h.hexdigest(),counts[k]] for k,h in hashes.items()})


def single(q,x):
    data=cr.enum(7)[1][x.view('u4')>>16]
    n,r=data.transpose(2,0,1)
    delta=ex.product(q,0,len(x))
    end=n+ex.nearest(delta)
    need(cr.good(7,end,r).all(),'Q exceeds direct range')
    image=rendered(end,r,np.full(n.shape,7,dtype='i1'))
    err=image.view('f4')-x.astype('f8')-delta/G
    return dict(error=dict(squared=float((err**2).sum()),max_abs=float(np.max(abs(err)))),
        outputs={'Q':[hashlib.sha256(image.tobytes()).hexdigest(),int((image!=x.view('u4')).sum())]})


def run(weights,pack):
    q=len(pack)==1
    if q:
        plan=ex.spec('Q',{'Q':pack[0]})
        records={str(k):single(plan[k],w) for k,w in weights.items()}
    else:
        patterns=library(pack)
        records={str(k):expected(x,patterns[k]) for k,x in weights.items()}
    owner=Bank(weights,pack)
    if not q:
        need(''.join(r['label'] for r in records.values())==owner.labels.hex(),'registration')
        need(owner.report['counts']=={k:r['counts'] for k,r in records.items()},'width counts')
    seen={'':owner.root}
    log=[]
    path=('Q','') if q else tuple(x for state in ORDERS for x in (state,''))+PATH
    for j,state in enumerate(path):
        result=owner.move(state)
        need(result['sha']==seen.setdefault(state,result['sha']),'state')
        if state:
            for k,w in weights.items():
                want,moved=records[str(k)]['outputs'][state]
                need(hashlib.sha256(memoryview(w).cast('B')).hexdigest()==want,'wrong matrix')
                if j<30:need(result['checks'][str(k)][2]==moved,'movement')
        log.append(result)
    need(owner.live==owner.root and not owner.order,'exit')
    return dict(report=owner.report,oracle=records,path=log,root=owner.root,packets=[gs.sha(p).hex() for p in pack])


if __name__=='__main__':
    weights=receive(sys.stdin.buffer,json.loads((HERE.parent/'response/domain.json').read_text()))
    before=json.loads((ARCHIVE/'verdict.json').read_text())
    need(gs.anchors(weights)==before['sha'],'root')
    for key,m in dict(**menus(),Q=(Q,)).items():
        print('checking',key,file=sys.stderr)
        print(json.dumps(dict(menu=key,**run(weights,m)),sort_keys=True,allow_nan=False),flush=True)
