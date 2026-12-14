"""Two additive baselines for exactly the same 3 FP32 projections and tree."""
from __future__ import annotations
from pathlib import Path
import ctypes as c
import math,struct
import numpy as np
import program12 as cl
import group_ops as gs
from checked import independent_tree,flat_program
from engine_gqa import Engine
from program12 import require,sha,GRID,LIMIT,W,H,HEADER,PIN,CLOCK

SIZE=48+3*(12+384+384)
META=struct.Struct('<BBBBd')
Q_MAGIC=b'Q212'
U_MAGIC=b'US12'
PAIRED=1
INDEPENDENT=0
COL=np.array([384*g+d for g in range(8) for d in range(128)],dtype=np.int64)


def scaled(source,ratios):
    """Strip unused terms, including room for them, and pay for all three multipliers."""
    prefix=HEADER.pack(U_MAGIC,1,1,3,PIN[:8])
    for s in gs.decode(source):
        require(s.axis==s.mode==0,'require a pure sibling shift')
        z=np.frombuffer(s.factors,'i1').reshape(gs.BANDS,5)
        prefix+=META.pack(s.site,s.axis,s.mode,s.shift,ratios[s.site])+s.rows+z[:,3:].tobytes()
    out=prefix+sha(prefix)
    require(len(out)==SIZE,'US12 length')
    decode(out)
    return out


def validate(x):
    require(type(x) is bytes and len(x)>=48 and x[-32:]==sha(x[:-32]),'seal')
    kind,v,r,k,model=HEADER.unpack_from(x)
    require((v,r,k,model)==(1,1,3,PIN[:8]),'version/shape/weights')
    require((kind,len(x)) in [(Q_MAGIC,4092),(U_MAGIC,SIZE)],'packet form')
    return kind


def rounding(x):
    """Inputs exactly represented after adopting the stipulated scale multiplication."""
    mag=np.floor(np.abs(x)+.5)
    require(mag.max(initial=0)<=32767,'increment exceeds encoded range')
    return np.copysign(mag,x).astype(np.int16)


def decode(blob):
    kind=validate(blob)
    data={}
    pos=HEADER.size
    for k in gs.SITES:
        if kind==Q_MAGIC:
            levels=[]
            scales=[]
            for count in (W,H):
                scale=struct.unpack_from('<e',blob,pos)[0]
                require(math.isfinite(scale) and scale>0,'bad factor scale')
                pos+=2
                codes=np.frombuffer(blob,'u1',count//4,pos)
                pos+=count//4
                edge=((codes[:,None]>>np.arange(0,8,2,dtype=np.uint8))&3).flatten()
                levels.append(np.array([-1,-3,1,3],dtype=np.int16)[edge])
                scales.append(scale)
            xs,ys=levels
            coeff=scales[0]*scales[1]*GRID
            values,ref=np.unique(ys,return_inverse=True)
            delta=rounding(coeff*(values[:,None]*xs))
        else:
            site,axis,mode,exp,s=META.unpack_from(blob,pos)
            pos+=META.size
            require(site==k and axis==mode==0 and exp<=5 and math.isfinite(s) and 0<s<=64,'bad shift')
            bits=np.frombuffer(blob,'u1',288,pos)
            mag=np.frombuffer(blob,'u1',96,pos+288)
            require(mag.max()<=127,'bad row')
            rows=np.repeat(mag.astype(np.int32),24)
            rows[np.unpackbits(bits,bitorder='little')!=0]*=-1
            pos+=384
            shifts=np.frombuffer(blob,'i1',384,pos).reshape(-1,2)
            pos+=384
            values,ref=np.unique(rows,return_inverse=True)
            delta=np.zeros((len(values),W),dtype=np.int16)
            for j in (0,1):
                changes=values[:,None]*(1<<exp)*shifts[:,j]
                delta[:,COL+128*j]=rounding(s*changes)[:,gs.BUCKET]
        require(0<len(values)<=255 and delta.shape==(len(values),W),'dimensions')
        row=np.ascontiguousarray(ref.reshape(H),dtype=np.uint8)
        dst=np.ascontiguousarray(delta)
        dst.flags.writeable=row.flags.writeable=False
        data[k]=(row,dst)
    require(pos+32==len(blob),'trailing bytes')
    return kind==U_MAGIC,data


def describe(blob):
    paired,data=decode(blob)
    return dict(paired=paired,bytes=len(blob),sha=sha(blob).hex(),
                levels={str(k):len(table) for k,(idx,table) in data.items()},
                table_bytes=sum(idx.nbytes+table.nbytes for idx,table in data.values()))


class Runner(Engine):
    """A known GS12 menu, plus two independently installable comparators."""
    def __init__(self,matrix,path,roots,small=False):
        super().__init__(matrix,path,roots,False,small)
        self.add=c.CDLL(str(Path(path).resolve())).fp_increment
        self.add.argtypes=[c.c_void_p,c.c_int,c.c_int,c.c_void_p,c.c_void_p,c.c_int,c.c_int,c.c_void_p]
        self.add.restype=c.c_int

    def move(self,target):
        with self.lock:
            before=CLOCK()
            require(type(target) in (list,tuple) and all(type(b) is bytes for b in target),'immutable menu')
            target=tuple(target)
            applied=self.active
            if not any(v[:4] in (Q_MAGIC,U_MAGIC) for v in target+applied):
                return super().move(target)
            require(self.healthy and len(applied)+len(target)==1,'additive compared only at root')
            require(self.ref._spans==tuple((k,x.ctypes.data,x.shape,x.dtype) for k,x in sorted(self.arrays.items()))
                 and all(v.flags.writeable and v.flags.c_contiguous for v in self.arrays.values()),'addresses')
            sign=1 if target else -1
            paired,tables=decode((target or applied)[0])
            payload=0
            for i,(row,mat) in tables.items():
                require(mat.dtype==np.int16 and row.dtype==np.uint8 and (row<len(mat)).all(),'table')
                # Max is over all eligible source words at opening. Ineligible ones never move.
                if self.high[i]+max(int(mat.max()),-int(mat.min()))>=LIMIT:
                    raise OverflowError('conservative bound')
                payload+=row.nbytes+mat.nbytes
            lookup=flat_program(target)
            require(lookup in self.roots,'missing destination')
            finish=self.roots[lookup]
            ready=CLOCK()
            self.healthy=False
            for k,a in self.arrays.items():
                row,mat=tables[k]
                rc=self.add(a.ctypes.data,len(a),len(mat),row.ctypes.data,mat.ctypes.data,int(paired),
                            sign,self.parts[k].ctypes.data)
                if rc:raise RuntimeError('unexpected write failure')
            commit=CLOCK()
            digest=self.collect()
            if digest!=finish:raise RuntimeError('failed verification')
            self.active=target
            self.healthy=True
            self.sha=digest
            return dict(digest=digest,static=True,stack=len(applied),next=len(target),operations=1,
                        encoded=sum(map(len,target)),params=payload,prepare_ns=ready-before,
                        input_ns=0,preflight_ns=0,write_and_leaf_ns=commit-ready,total_ns=CLOCK()-before)
