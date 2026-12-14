"""Scalar inverse. Does not import the forward map, C kernel or fitted parameters."""
import hashlib
import struct


def check(test):
    if not test:
        raise ValueError('invalid native encoding')


def ungzip(data):
    check(len(data)==3168)
    # Reconstruct the exponent sequence directly from the bit string.
    field=int.from_bytes(data[2304:],'little')
    p=0
    def bit():
        nonlocal p
        p+=1
        return field>>(p-1)&1
    width=2**32
    current=sum(bit()<<(31-i) for i in range(32))
    low=0
    freq=[1]*32
    restored=[]
    for j in range(2304):
        total=j+32
        count=((current-low+1)*total-1)//width
        check(0<=count<total)
        a=0
        for digit,num in enumerate(freq):
            b=a+num
            if count<b:
                break
            a=b
        left=width*a//total
        width=width*b//total-left
        low+=left
        check(low<=current<low+width)
        while True:
            if low+width<=1<<31:
                start=0
            elif low>=1<<31:
                start=1<<31
            elif low>=1<<30 and low+width<=3<<30:
                start=1<<30
            else:
                break
            low=2*(low-start)
            current=2*(current-start)+bit()
            width*=2
        freq[digit]+=1
        label=data[j]
        restored.append((96+digit)*128+(label&127)+(label//128)*32768)
    return struct.pack('<2304H',*restored)


def triplet(vec):
    strong=tuple(i for i,n in enumerate(vec) if n%32768>8191)
    check(len(strong)==3 and all(n%32768>=15168 for n in (vec[i] for i in strong)))
    weak=[i for i in range(8) if i not in strong]
    perm=strong+tuple(weak)
    for group,offsets in enumerate(((0,1,2),(0,1,3),(0,1,5),(0,2,5))):
        for turn in range(8):
            if set(strong)=={(q+turn)%8 for q in offsets}:
                signs=sum((vec[j]//32768)<<k for k,j in enumerate(strong))
                k=(8*group+turn)*8+signs
                bits=0
                # Compute the parity correction by cycle decomposition.
                used=set()
                cycles=0
                for start in range(8):
                    if start in used:
                        continue
                    cycles+=1
                    i=start
                    while i not in used:
                        used.add(i)
                        i=perm[i]
                for i,j in enumerate(strong):
                    bits|=(15231-(vec[j]&32767))<<(6*i)
                for i,j in enumerate(weak):
                    sign=vec[j]//32768
                    if not i:
                        sign^=(8-cycles+signs.bit_count())%2
                    bits|=((vec[j]%32768)+8192*sign)<<(18+i*14)
                return bits,k
    raise ValueError('invalid position')


def decode(chunk,idx,mode,prefix):
    """Two fields, returned as independent bit strings. No digest or original header input."""
    recovered=bytearray()
    states=bytearray()
    for j,w in enumerate(struct.iter_unpack('<8H',chunk)):
        state=code=0
        if mode=='triple':
            state,code=triplet(w)
        else:
            for at in range(4):
                sa,x=divmod(w[at*2],32768)
                sb,y=divmod(w[at*2+1],32768)
                check(x<15232 and y<15232)
                if mode=='levels':
                    band,ex=divmod(15231-x,256)
                    check(band<2 and y<8192)
                    k=2*band+sa
                    address=ex|(y<<8)|(sb<<21)
                else:
                    k=(0,1,3,2)[sa+2*sb]
                    if mode=='phase' and sa!=sb:
                        x,y=y,x
                    if mode=='square':
                        check(x>=13184 and y>=13184)
                        address=(15231-x)+(15231-y)*2048
                    else:
                        check(mode in ('phase','fixed'))
                        address=prefix[x+1]-15232+y
                        check(address>=prefix[x])
                code+=k*4**at
                state|=address<<(22*at)
        for q in range(4):
            const=idx*1152+4*j+q+0x9e3779b9
            for factor,n in [(0x7feb352d,16),(0x846ca68b,15),(1,16)]:
                const=(const^(const>>n))*factor%2**32
            state^=(const%2**22)<<(22*q)
        states.extend(state.to_bytes(11,'little'))
        recovered.append(code)
    return ungzip(states),recovered


def witness(words,ids,mode,pref):
    prefix=list(map(int,pref))
    root=hashlib.sha256()
    body=bytearray()
    for i,row in enumerate(ids):
        data,k=decode(words[row].tobytes(),i,mode,prefix)
        root.update(data)
        body.extend(k)
    h=hashlib.sha256(b'Inkling-2-Mini/lm_head.weight/P0'+root.digest()+
                     b''.join(struct.pack('<I',v) for v in ids)).digest()
    arm=('phase','fixed','square','levels','triple').index(mode)
    begin=struct.pack('<4sBBHHH20s',b'PT01',1,arm,len(ids),2304,8 if arm==4 else 2,h[:20])
    wire=begin+hashlib.sha256(begin+body).digest()+body
    return {'root':root.hexdigest(),'program':hashlib.sha256(wire).hexdigest(),
            'payload':hashlib.sha256(body).hexdigest(),'nbytes':len(wire)}
