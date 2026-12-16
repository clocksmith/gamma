"""Select 170 cache entries and describe their use without storing expert weights."""
from hashlib import sha256
from math import isfinite
from struct import pack, unpack

ARMS=('four','eight','pooled','individual')
GAINS=(0,0,24,340)
LIDS=(*range(6),*range(18,24))
ADDR=tuple(i for i in range(1,128) if i.bit_length()%2==1)


def validate(banks):
    if len(banks)!=12 or any(len(b)<8 or b!=sorted(set(b)) or b[0]<0 or b[-1]>127 for b in banks):
        raise ValueError('bank')
    if [sum(map(len,b)) for b in (banks[:8],banks[8:])]!=[85,85]:
        raise ValueError('capacity')


def choose(counts):
    if len(counts)!=12 or any(len(c)!=128 or any(type(v)!=int or v<0 for v in c) for c in counts):
        raise ValueError('counts')
    selected=[sorted(range(128),key=lambda j:-c[j])[:8] for c in counts]
    for group in [range(8),range(8,12)]:
        free=sorted((-counts[i][j],i,j) for i in group for j in range(128) if j not in selected[i])
        for _,i,j in free[:85-8*len(group)]:selected[i].append(j)
    for b in selected:b.sort()
    validate(selected)
    return selected


def pack_table(arm,banks,gains):
    validate(banks)
    k=ARMS.index(arm)
    if len(gains)!=GAINS[k] or any(not isfinite(x) or abs(x)>3 for x in gains):
        raise ValueError('gain')
    data=b'BANK15A'+bytes([k])+b''.join(sum(1<<j for j in row).to_bytes(16,'little') for row in banks)
    data+=pack('<%de'%len(gains),*gains)
    return data+sha256(data).digest()


def parse(data):
    if (len(data)<232 or data[:7]!=b'BANK15A' or data[7]>=len(ARMS)
            or sha256(data[:-32]).digest()!=data[-32:] or len(data)!=232+2*GAINS[data[7]]):
        raise ValueError('packet')
    arm=ARMS[data[7]]
    b=[int.from_bytes(data[i:i+16],'little') for i in range(8,200,16)]
    banks=[[j for j in range(128) if v>>j&1] for v in b]
    gains=list(unpack('<%de'%GAINS[data[7]],data[200:-32]))
    if pack_table(arm,banks,gains)!=data:raise ValueError('roundtrip')
    return arm,banks,gains


def placement(banks):
    validate(banks)
    used=[set() for _ in range(4)]
    table=[]
    total=0
    for j,group in enumerate([range(8),range(8,12)]):
        entries=[(LIDS[i],e) for i in group for e in banks[i]]
        for (i,e),a in zip(entries,ADDR,strict=True):
            for s,bytes_per_unit in enumerate([2654208,165888,1327104,82944]):
                size=1+int((s%2)!=j)
                for cell in range(size*a,size*(a+1)):
                    if cell in used[s] or cell>=256:raise ValueError('overlap')
                    used[s].add(cell)
                    total+=bytes_per_unit
            table.append([i,e,a])
    if any(len(x)!=255 for x in used):raise ValueError('allocation')
    return table,total
