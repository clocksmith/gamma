"""Read the fixed library identifier, recovery data and the entire original
numerical library from the current deployment. No factors, mutable routing
data, unmerged starting array or expected hash is passed to this process."""
import sys,struct,resource
from pathlib import Path
import numpy as np
from coords import I,P,lib,LO,LENGTH,require,tiles,digest,words

HEADER=struct.Struct('<4sBBBBIIII32s32s32s13s')
BOOT=HEADER.size
SHAPES=((1024,2304),(3072,2304),(2304,3072),(3072,2304),(384,2304),(1024,2304))*24
TRAILER=struct.Struct('<4sBBII32sQ')
INDEX=struct.Struct('<I32s')
lib.receive.argtypes=[P,I,I,P,P,P,P]
lib.receive.restype=I

class Reader:
    def __init__(self,raw):
        require(type(raw) is bytes and len(raw)==50 and raw[0]<=4 and raw[1] in (16,64),'decoder')
        self.raw=raw
        for a in range(2,50,6):
            key=raw[a:a+6]
            require(max(key)<4*raw[1] and key[0]%2==key[2]%2==1 and key[1]%4==2 and
                all(c%4==0 for c in key[3:]) and (raw[0] in (1,4) or not any(key[3:])),'coefficients')
        self.key=None
        self.position=self.records=0

    def extract(self,z,site,part):
        words(z)
        flat=z.ravel()
        require(np.all((flat&32767)<31744),'non-finite values')
        live=flat[LENGTH[flat]!=1]
        require(len(live)>BOOT*8,'no prefix')
        head=live[:BOOT*8]
        message=live[BOOT*8:]
        header=np.packbits(((head-LO[head])%2).astype('u1'),bitorder='little').tobytes()
        tag,i,t,arm,mask,length,start,count,bits,sha,base,proof,zero=HEADER.unpack(header)
        require(tag==b'PC05' and i==site and t==part and not any(zero) and
                1<=mask<=15 and arm==self.raw[0],'strip')
        require(start==self.position and 0<=start<=start+count<=length<=80000000 and
                bits<=14*z.size,'bounds')
        value=(arm,mask,length,sha)
        if not self.key:self.key=value
        require(value==self.key,'inconsistent library')
        amt=count+(bits+7)//8
        require(8*amt<=len(message)<=12*amt,'density')
        out=np.empty(amt,'u1')
        failure=lib.receive(message.ctypes.data,len(message),amt,self.raw,
                            LENGTH.ctypes.data,LO.ctypes.data,out.ctypes.data)
        require(not failure,'receipt error %d'%failure)
        body=out.tobytes()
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
