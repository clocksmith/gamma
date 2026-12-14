"""Symmetric integer coding and public-array framing. Decoding uses the published dimensions only."""
import os,zlib,lzma,struct,ctypes as ct,subprocess,hashlib
from pathlib import Path
import json
import numpy as np

BOOK=(1,2,6)
FIXED_SIZES=(6881280,26738688,34996224)
SCOPE=('all','factor_role','tensor')
HIGH=('bytes','magnitude','exponent','conditional','bits','conditioned_bits','top_four')
LOW=('low_raw','low_bytes','low_conditional')
HEADER=struct.Struct('<4sBBII32s')
FIELD=struct.Struct('<BBBBII')
NAMES=('raw','DEFLATE','DEFLATE_planes','XZ','XZ_planes','Zstd','Zstd_planes','arithmetic')
P=ct.c_void_p
N=ct.c_size_t
I=ct.c_int
lib=ct.CDLL(os.environ['FACTOR_LIB'])
lib.factor_channel.argtypes=[P,N,P,N,I,I,I,P,N,ct.POINTER(N)]
lib.factor_channel.restype=I

def require(test,m):
    if not test:raise ValueError(m)

def digest(blob):return hashlib.sha256(blob).digest()

def dimensions(index):
    i=BOOK.index(index)
    row=json.loads(Path('../peft_check/results.json').read_bytes())['rows'][index-1]
    r=row['rank'];w=2 if index==6 else 4
    layers=sorted((n,k,t['B'][0],t['A'][1]) for k,t in row['groups'].items() for n in t['layers'])
    parts=np.array([length*r for n,k,height,width in layers for length in (width,height)],'<u4')
    require(int(parts.sum())*w==FIXED_SIZES[i] and len(layers)==row['targets'],'schema')
    return parts,w

def channel(x,parts,kind,scope,compressed=None):
    require(parts.dtype=='<u4' and parts.flags.c_contiguous,'segment ordering')
    count=int(parts.sum())
    inv=compressed is not None
    if inv:
        vals=np.empty(count,'<u2')
        buf=np.frombuffer(compressed,dtype='u1')
        require(len(buf)<=4*count+64,'large component')
    else:
        require(x.shape==(count,) and x.dtype=='<u2' and x.flags.c_contiguous,'input dimensions')
        vals=x
        buf=np.empty(4*count+64,'u1')
    size=N()
    code=lib.factor_channel(vals.ctypes.data,len(vals),parts.ctypes.data,len(parts),kind,scope,inv,
                            buf.ctypes.data,len(buf),ct.byref(size))
    require(not code,'arithmetic channel '+str(code))
    if not inv:return buf[:size.value].tobytes()
    require(channel(vals,parts,kind,scope)==compressed,'canonical arithmetic stream')
    return vals

def split(blob,width):
    require(width in (2,4) and len(blob)%width==0,'field width')
    x=np.frombuffer(blob,'<u2').reshape(-1,width//2)
    return [x[:,j].copy() for j in reversed(range(width//2))]

def collapse(words):
    if len(words)==1:return words[0].tobytes()
    return np.stack(words[::-1],axis=1).tobytes()

def dimensions_ok(index,body,width):
    return len(body)==FIXED_SIZES[BOOK.index(index)] and width==(2 if index==6 else 4)

def zstandard(blob,unpack=False,expected=None):
    # External CLI in single-thread mode. The argument list never contains data.
    cmd=['zstd','-q','-c','--single-thread','-d' if unpack else '-19']
    if not unpack:cmd.append('--stream-size='+str(len(blob)))
    if unpack:
        # The only accepted frames are local encodes with a known finite length.
        require(expected is not None and 0<expected<=max(FIXED_SIZES),'zstd size')
        with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
            import threading
            def feed():
                try:p.stdin.write(blob)
                finally:p.stdin.close()
            t=threading.Thread(target=feed);t.start()
            result=p.stdout.read(expected+1)
            if len(result)>expected:p.kill()
            t.join()
            require(p.wait()==0 and len(result)==expected,'zstd decode')
            return result
    return subprocess.run(cmd,input=blob,stdout=subprocess.PIPE,check=True).stdout

def general(k,raw,width):
    if k==0:return raw
    data=np.frombuffer(raw,'u1').reshape(-1,width).T.tobytes() if not k%2 else raw
    if k in (1,2):return zlib.compress(data,9)
    if k in (3,4):return lzma.compress(data,preset=3)
    require(k in (5,6),'codec')
    return zstandard(data)

def unpack_general(k,blob,width,length):
    if k==0:out=blob
    elif k in (1,2):
        stream=zlib.decompressobj()
        out=stream.decompress(blob,length+1)
        require(stream.eof and not stream.unused_data and not stream.unconsumed_tail,'zlib bounds')
    elif k in (3,4):
        stream=lzma.LZMADecompressor(memlimit=128*1024**2)
        out=stream.decompress(blob,max_length=length+1)
        require(stream.eof and not stream.unused_data,'XZ bounds')
    elif k in (5,6):out=zstandard(blob,True,length)
    else:raise ValueError('codec')
    require(len(out)==length,'output length')
    if k and not k%2:out=np.frombuffer(out,'u1').reshape(width,-1).T.tobytes()
    return out

def frame(index,method,body,raw):
    require(len(raw)==FIXED_SIZES[BOOK.index(index)] and 0<len(body)<=len(raw),'component')
    return HEADER.pack(b'TF02',index,method,len(raw),len(body),digest(raw))+body

def unpack_body(data,parts,width):
    require(len(data)>=FIELD.size,'field header')
    h,g,k,f,a,b=FIELD.unpack_from(data)
    require(FIELD.size+a+b==len(data) and 0<=h<=6 and 0<=g<=2 and a,'field framing')
    require((width==4 and 8<=k<=10 and 0<=f<=2 and b) or
            (width==2 and (k,f,b)==(255,255,0)),'low plane')
    j=FIELD.size+a
    outputs=[channel(None,parts,h,g,data[FIELD.size:j])]
    if width==4:outputs.append(channel(None,parts,k,f,data[j:]))
    return collapse(outputs)

def unpack(frame_bytes,index):
    parts,width=dimensions(index)
    require(len(frame_bytes)>HEADER.size,'short stream')
    magic,number,method,length,used,sha=HEADER.unpack_from(frame_bytes)
    require(magic==b'TF02' and number==index and length==int(parts.sum())*width and
            0<used<=length and used+HEADER.size==len(frame_bytes),'public schema')
    data=frame_bytes[HEADER.size:]
    if method==7:raw=unpack_body(data,parts,width)
    else:raw=unpack_general(method,data,width,length)
    require(len(raw)==length and digest(raw)==sha,'data identity')
    return raw


if __name__=='__main__':
    import sys
    index=int(sys.argv[1])
    b=sys.stdin.buffer.read(FIXED_SIZES[BOOK.index(index)]+HEADER.size+1)
    sys.stdout.buffer.write(unpack(b,index))
