"""Emit generated pair tests with complete C oracle images for local software execution."""
from pathlib import Path
import hashlib,struct,json,os,sys
import numpy as np
import program12 as cl

SITES=(11,17,23)


def cpu_tree(x):
    parts=[hashlib.sha256(x[i:i+2560]).digest() for i in range(0,len(x),2560)]
    while len(parts)>1:
        if len(parts)%2:parts.append(parts[-1])
        parts=[hashlib.sha256(a+b).digest() for a,b in zip(parts[::2],parts[1::2])]
    return parts[0].hex()


def key(seq):
    return '.'.join(cl.sha(q).hex() for q in seq)


def network(k,rows=16):
    r=np.random.default_rng(1967+k)
    matrix=r.integers(-4759038,4759038,(rows,3072)).astype(np.float32)*np.float32(2**-23)
    matrix.ravel()[::211]=-0.
    matrix.ravel()[::79]=.000000714123
    matrix.ravel()[::509]=3.
    matrix.ravel()[::127]=np.float32(-2e-41)
    # Positive zero, rounding ties and phase-wrap boundaries.
    matrix[1,:10]=np.asarray([0,1,-1,512,-512,8192,-8192,3,-513,513],dtype='f4')*np.float32(2**-23)
    return matrix


def generate(plans):
    values={}
    g=np.random.default_rng(23379475)
    for label,(mode,axis,layout) in plans.items():
        steps=[]
        for k in SITES:
            n,m=cl.OPTIONS[layout]
            row=g.integers(-128,128,n,dtype=np.int8)
            factors=g.integers(-128,128,(m,5),dtype=np.int8)
            for j,on in enumerate(cl.enable(mode)):
                if not on:factors[:,j]=0
            steps.append(cl.Step(k,axis,mode,2,layout,row.tobytes(),factors.tobytes()))
        values[label]=cl.encode(steps)
    return values


def emit(folder,w,values,order,invalid=0):
    folder.mkdir()
    r=cl.Runtime(w,os.environ['LIFT'],mini=True)
    expected={}
    images={}
    flat={}
    def save(state):
        root=key([values[k] for k in state])
        trees=[]
        for k in SITES:
            x=w[k].tobytes()
            trees.append(cpu_tree(x+struct.pack('<4sIII',b'CL12',k,*w[k].shape)))
            (folder/f'{state}.{k}.bin').write_bytes(x)
        cl.require(trees==expected.setdefault(root,trees),'duplicate state')
        images[state]=root
        flat[state]=cl.anchors(w)
    save('')
    for label in order:
        seq=[values[k] for k in label]
        if not invalid:
            r.move(seq)
            save(label)
        else:
            try:r.move(seq)
            except OverflowError:pass
            else:raise ValueError('invalid test did not reject')
            cl.require(r.root==cl.anchors(w),'reference failure')
            expected[key(seq)]=expected['']
    cl.require(r.root==cl.anchors(w) and not r.active,'final state')
    for name,raw in values.items():(folder/(name+'.bin')).write_bytes(raw)
    return dict(roots=expected,digests=flat,order=order,labels=list(values),error=invalid)


def main(folder):
    valid=generate(dict(A=(3,1,1),B=(1,0,1),C=(2,2,0),D=(4,2,2),E=(0,1,3)))
    order=['A','AB','ABC','BC','C','','B','AB','B','','BC','','C','D','','E','','ABCDE','CDE','D','']
    spec={'clean':emit(folder/'clean',{i:network(i) for i in SITES},valid,order)}
    force=cl.encode([cl.Step(i,0,0,1,0,bytes([1])*24,bytes([0,0,0,1,0])*24) for i in SITES])
    for name,value,flag in [('overflow',(2**24-1)*2**-23,1),('nan',float('nan'),2)]:
        x={i:network(i) for i in SITES}
        x[23][-1,-2]=value
        x[23][-1,-1]=0.
        spec[name]=emit(folder/name,x,{'X':force},['X'],flag)
    return spec


if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1])),indent=1,sort_keys=True))
