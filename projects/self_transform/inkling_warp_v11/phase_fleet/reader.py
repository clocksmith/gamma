"""Clean-process reader for the public four-program deployment format.
Only the projection stream, fixed numerical shapes and decoder are input.
No target factors or starting arrays appear here.
"""
import sys,struct,resource
from pathlib import Path
import numpy as np
from coords import I,P,lib,LO,coord,require,tiles,digest
import labels

HEADER=struct.Struct('<4sBBBBIIII32s32s32s13s')
BOOT=HEADER.size
assert BOOT==133
lib.read4.argtypes=[I,P,P,I,I,P,P]
lib.read4.restype=I
SHAPES=((1024,2304),(3072,2304),(2304,3072),(3072,2304),(384,2304),(1024,2304))*24
TRAILER=struct.Struct('<4sBBII32sQ')
INDEX=struct.Struct('<I32s')


def read_labels(raw,mode,mask):
    # Decode the literal bytes without using the writer's complex exponent
    # evaluation, endpoint enumeration or table construction.
    require(mode in (1,2,3) and 0<mask<=15 and len(raw)==1376,'mode, mask or public rule')
    answer=[]
    for t,n,before in ((2,36,0),(3,54,18),(4,81,45)):
        width=[2]*(4-t)+[3]*t
        begin=(mask*86 if mode==2 else 0)+before
        for address in range(n):
            u=address
            x=[]
            for v in width:
                u,a=divmod(u,v)
                x.append(a)
            nibble=(raw[begin+address//2]>>(4*(address%2)))&15
            if mode==1:
                a=(x[0]+2*x[1]+nibble)%4
                b=(x[2]+2*x[3]+nibble//4)%4
                nibble=a+4*b
            elif mode==3:nibble=sum((k%2)*2**j for j,k in enumerate(x))
            answer.append(nibble)
    return np.array(answer,dtype='u1')


def pull(z,p,offset,n,bank):
    require(n>=0 and offset>=0 and (offset+n)*4<=len(p) and bank.shape==(171,) and
            bank.dtype==np.uint8 and bank.flags.c_contiguous,'bounds')
    raw=np.empty(n,'u1')
    rc=lib.read4(z.size,z.ctypes.data,p.ctypes.data,offset,n,raw.ctypes.data,bank.ctypes.data)
    require(not rc,'digit '+str(rc))
    return raw.tobytes()


class Reader:
    def __init__(self,raw):
        self.raw=raw
        self.common=read_labels(raw,3,1)
        self.key=None
        self.position=0
        self.records=0

    def extract(self,z,site,part):
        points=coord(z)
        header=pull(z,points,0,BOOT,self.common)
        tag,i,t,arm,mask,length,start,count,bits,sha,base,proof,zero=HEADER.unpack(header)
        require(tag==b'FF04' and site==i and part==t and not any(zero),'strip')
        require(start==self.position and 0<=start<=start+count<=length<=80000000 and
                bits<=14*z.size,'buffer')
        value=(arm,mask,length,sha)
        if self.key is None:
            self.mapping=read_labels(self.raw,arm,mask)
            self.key=value
        require(value==self.key,'inconsistent library')
        body=pull(z,points,BOOT,count+(bits+7)//8,self.mapping)
        require(digest(header[:88],LO[z],body)==proof,'strip digest')
        self.position+=count
        self.records+=1
        return body[:count],INDEX.pack(bits,base)+body[count:]


def read_all(inputs,output,rules,shapes=SHAPES):
    dec=Reader(rules)
    pieces=bytearray()
    extra=bytearray()
    for i,(h,w) in enumerate(shapes):
        for t,cut in enumerate(tiles(h)):
            data=inputs.read((cut.stop-cut.start)*w*2)
            z=np.frombuffer(data,dtype='<u2').reshape(cut.stop-cut.start,w)
            fragment,ranks=dec.extract(z,i,t)
            pieces.extend(fragment)
            extra.extend(ranks)
    require(not inputs.read(1),'extra weights')
    arm,mask,length,sha=dec.key
    require(dec.position==len(pieces)==length and digest(pieces)==sha,'library checksum')
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    output.write(TRAILER.pack(b'OUT4',arm,mask,length,dec.records,sha,rss))
    output.write(pieces)
    output.write(extra)


if __name__=='__main__':
    require(len(sys.argv)==1,'no side inputs')
    read_all(sys.stdin.buffer,sys.stdout.buffer,Path('decoder.bin').read_bytes())
