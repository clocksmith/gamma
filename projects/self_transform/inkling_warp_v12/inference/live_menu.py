"""Construct reference trees with scalar GS12 and independent NumPy increments."""
from pathlib import Path
import json,struct,hashlib
import numpy as np
import group_ops as g
import program12 as cl
from checked import independent_tree,flat_program
from engine_gqa import reference
import merge12 as inc
from program12 import require,GRID,W,CLOCK

REGULAR='ABC'
FIT={'A':'sibling','B':'cross','C':'real','T':'shift','Q':'q2'}
PERM=('AQF','FQA','QFA','AFQ','FAQ')
STREAM=('A','AB','ABC','BC','C','','B','BC','BA','A','B','')


def schedule():
    rows=[]
    for b,order in enumerate(PERM):
        for state in STREAM:rows.append((b,'stream',state))
        for step in 'TU'+order:
            rows.append((b,'observe' if step in 'TU' else 'time',step))
            if step!='F':rows.append((b,'undo',''))
    return rows


def menu(folder,images):
    packets={k:(folder/(v+'.bin')).read_bytes() for k,v in FIT.items()}
    weights=json.loads(Path(images).read_bytes())
    plain=(folder/'no-both.bin').read_bytes()
    require(g.ablate(packets['A'],0)==plain,'wrong source')
    packets['U']=inc.scaled(plain,{i:weights[str(i)]['U']['scale'] for i in g.SITES})
    return packets


def states(packets):
    return {k:tuple(packets[c] for c in k) for k in sorted({s for _,_,s in schedule()}-{'F'})}


def changes(blob):
    """Compute the coded dimensions afresh, bypassing the live table decoder."""
    inc.validate(blob)
    if blob[:4]==inc.Q_MAGIC:
        from compact import unpack
        # The original unmerged implementation decodes actual FP32 h and w.
        for i,(a,b) in unpack(blob).items():
            yield i,False,(a.detach().numpy().astype('f8')*GRID,b.detach().numpy().astype('f8'))
    else:
        for j in range(3):
            start=16+780*j
            i,axis,mode,width,bump=struct.unpack_from('<BBBBd',blob,start)
            require((i,axis,mode)==(g.SITES[j],0,0),'header')
            signs=blob[start+12:start+300]
            mags=blob[start+300:start+396]
            shifts=blob[start+396:start+780]
            rows=np.array([(1-2*((signs[r//8]>>(r%8))&1))*mags[r//24]*(2**width)
                           for r in range(2304)],dtype='i8')
            def val(z):return z if z<=127 else z-256
            vec=np.zeros(W,dtype='i8')
            for head in range(24):
                if head%3==2:continue
                for r in range(128):
                    band=(head//3)*24+(3*r)//16
                    vec[head*128+r]=val(shifts[2*band+head%3])
            yield i,True,(vec[None,:],rows[:,None],bump)


def add_reference(arrays,blob,sign):
    """Operate one 16-row leaf at a time. No unedited matrix survives an update."""
    notes={}
    for i,paired,parts in changes(blob):
        x=arrays[i]
        moved=excluded=loss=energy=0
        error=0.
        for r in range(0,len(x),16):
            block=x[r:r+16]
            ideal=parts[0]*parts[1][r:r+len(block)]
            if paired:ideal=ideal*parts[2]
            delta=np.trunc(ideal+np.sign(ideal)*.5).astype('i8')*sign
            old=block.astype('f8')*GRID
            ok=(np.abs(old)<2**24)&(old==np.trunc(old))&(block.view('u4')!=0x80000000)
            if paired:
                flags=ok.reshape(-1,8,3,128)
                yes=flags[:,:,0]&flags[:,:,1]
                flags[:,:,0]=flags[:,:,1]=yes
                flags[:,:,2]=False
            delta[~ok]=0
            new=old+delta
            require(np.all(np.isfinite(new)) and (abs(new[ok])<2**24).all(),'domain')
            block[ok]=new[ok]/GRID
            require(np.array_equal(block.astype('f8')*GRID-old,delta),'changed words')
            moved+=np.count_nonzero(delta)
            excluded+=np.count_nonzero(~ok)
            energy+=float((ideal*ideal).sum())
            error+=float(((ideal-sign*delta)**2).sum())
            loss+=np.count_nonzero(~ok&(ideal!=0))
        notes[str(i)]=dict(sha=hashlib.sha256(memoryview(x).cast('B')).hexdigest(),
                   moved=int(moved),excluded=int(excluded),skipped=int(loss),energy=energy,
                   error=error,relative_l2=(error/energy)**.5 if energy else 0.)
    return notes


def register(arrays,path,states):
    states=dict(states)
    check={}
    wall={}
    base=cl.anchors(arrays)
    begin=CLOCK()
    library=reference(arrays,path,[x for n,x in states.items() if n not in ('U','Q')])
    wall['group']=CLOCK()-begin
    for k in ('Q','U'):
        begin=CLOCK()
        blob,=states[k]
        check[k]=add_reference(arrays,blob,1)
        library[flat_program((blob,))]=independent_tree(arrays)
        add_reference(arrays,blob,-1)
        require(cl.anchors(arrays)==base,'reference return')
        wall[k]=CLOCK()-begin
    by_name={k:library[flat_program(v)] for k,v in states.items()}
    require(len(set(by_name.values()))==len(by_name),'two destinations collide')
    return library,dict(roots=by_name,targets=check,ns=wall,base=base)
