"""Reference enumeration using exact binary16 words. No model, C or NumPy."""
import struct,hashlib
from collections import Counter
from itertools import groupby

CHOICES=('left','center','right')

def cast(j):
    x=struct.unpack('<e',struct.pack('<H',j))[0]
    i=struct.unpack('<I',struct.pack('<f',x))[0]
    # Round to nearest, ties to even. Nonfinites have singleton intervals
    # and are not among the tested input weights.
    return (i>>16)+int((i&65535)>32768 or ((i&65535)==32768 and (i>>16)&1))

def classify(j):
    if (j&32767)>=31744:return -1,j
    return j>>10,cast(j)

def verify_layout(layout):
    position=CHOICES.index(layout)
    widths=Counter()
    starts=[]
    sizes=[]
    casts=[]
    for key,entries in groupby(range(65536),classify):
        words=list(entries)
        n=len(words)
        widths[n]+=1
        k=words[0]
        if n==7:
            lens=[2,2,2];lens[position]=3
        else:
            # Allocate as many triples as possible and leave only pairs.
            t=n//3
            if n%3==1 and n>1:t-=1
            lens=[1] if n==1 else [3]*t+[2]*((n-t*3)//2)
        if sum(lens)!=n:raise ArithmeticError('partition error')
        for a in lens:
            starts.extend([k]*a);sizes.extend([a]*a)
            casts.extend([key[1] if key[0]>=0 else 0]*a)
            k+=a
    return widths,starts,sizes,casts

def pins(layout):
    widths,starts,sizes,casts=verify_layout(layout)
    return dict(runs=widths[7],words=len(starts),starts=hashlib.sha256(struct.pack('<65536H',*starts)).hexdigest(),
                widths=hashlib.sha256(bytes(sizes)).hexdigest(),casts=hashlib.sha256(struct.pack('<65536H',*casts)).hexdigest())
