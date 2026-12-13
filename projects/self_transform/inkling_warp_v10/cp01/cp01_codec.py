"""Transport only. Ordered sites 17 and 23, signed little-endian rank-four cores.
The caller binds the checkpoint, tokenizer, decoder and arithmetic by digest.
"""
from hashlib import sha256
from struct import Struct

HEADER=Struct('<4s32sIIBBH')
META=Struct('<18BB32h8h')
VOCAB=200058

def check(condition):
    if not condition: raise ValueError('invalid CP01 encoding or packet over budget')

def common(seqs):
    return next((i for i,v in enumerate(zip(*seqs)) if len(set(v))!=1),min(map(len,seqs)))

def share(seqs):
    a=common(seqs)
    b=common([s[a:][::-1] for s in seqs])
    return [seqs[0][:a],seqs[0][len(seqs[0])-b:]], [s[a:len(s)-b] for s in seqs]

def stream(tokens,refs):
    bits=0
    n=0
    last={}
    for i,x in enumerate(tokens):
        check(type(x) is int and 0<=x<VOCAB)
        dist=i-last.get(x,-256)
        last[x]=i
        if refs:
            ref=dist<=255
            bits|=int(ref)<<n
            n+=1
            if ref:
                bits|=dist<<n
                n+=8
                continue
        bits|=x<<n
        n+=18
    return bits.to_bytes((n+7)//8,'little')

def encode(seqs,labels,targets,cores,params,pin,refs=False,limit=512):
    check(len(pin)==32 and len(seqs)==len(labels)==8 and len(targets)==2)
    check(all(0<len(s)<=255 for s in seqs) and all(x in (0,1) for x in labels))
    check(all(labels[i]!=labels[i+1] and seqs[i]!=seqs[i+1] for i in range(0,8,2)))
    check(all(type(x) is int and 0<=x<VOCAB for x in targets) and targets[0]!=targets[1])
    check(len(cores)==32 and len(params)==8 and all(type(x) is int and -32768<=x<=32767 for x in (*cores,*params)))
    chunks,mid=share([list(s) for s in seqs])
    for i in range(0,8,2):
        ends,rest=share(mid[i:i+2])
        chunks.extend(ends+rest)
    tokens=sum(chunks,[])
    payload=stream(tokens,refs)
    check(HEADER.size+META.size+len(payload)+16<=limit<=512)
    h=HEADER.pack(b'CP01',pin,*targets,int(refs),4,len(tokens))
    m=META.pack(*map(len,chunks),sum(x<<i for i,x in enumerate(labels)),*cores,*params)
    body=h+m+payload
    return body+sha256(body).digest()[:16]

def decode(packet,pin):
    check(HEADER.size+META.size+16<=len(packet)<=512)
    body=packet[:-16]
    check(sha256(body).digest()[:16]==packet[-16:])
    magic,binding,y,n,refs,rank,count=HEADER.unpack_from(body)
    check(magic==b'CP01' and pin==binding and refs in (0,1) and rank==4)
    meta=META.unpack_from(body,HEADER.size)
    check(count==sum(meta[:18]))
    bits=int.from_bytes(body[HEADER.size+META.size:],'little')
    tokens=[]
    for _ in range(count):
        ref=refs and bits&1
        bits>>=refs
        if ref:
            dist=bits&255
            check(1<=dist<=len(tokens))
            tokens.append(tokens[-dist])
            bits>>=8
        else:
            tokens.append(bits&262143)
            bits>>=18
    chunks=[]
    for length in meta[:18]:
        chunks.append(tokens[:length])
        tokens=tokens[length:]
    seqs=[]
    for i in range(2,18,4):
        a,b,u,v=chunks[i:i+4]
        seqs.extend(chunks[0]+a+w+b+chunks[1] for w in (u,v))
    args=(seqs,[(meta[18]>>i)&1 for i in range(8)],(y,n),list(meta[19:51]),list(meta[51:]),binding,bool(refs))
    check(encode(*args)==packet)
    return args
