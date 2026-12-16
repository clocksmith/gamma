"""Compute equal-budget work allocations with and without tying repeated visits."""
from hashlib import sha256
from math import isfinite

ARMS=('fixed','unbiased','mass','error','shared','visit','rotate')
GROUPS=(tuple(range(6,42)),(*range(6),42,43),tuple(range(44,48)))
WIDTHS=(4,6,8)
BASE='5c8c0ffad2126ab50859d0e3be44638e42784cbef8c967512666d34b549f9707'


def validate(k):
    if len(k)!=48 or any(q not in WIDTHS for q in k):
        raise ValueError('illegal width')
    for group in GROUPS:
        if sum(k[s] for s in group)!=6*len(group):
            raise ValueError('unequal work')


def plan(cost,shared=False):
    # The three groups keep counted work fixed for the recurrent core
    # and for each of the two formats that might require transfer.
    if not(len(cost)==48 and all(len(r)==2 and all(isfinite(q) and q>=0 for q in r) for r in cost)):
        raise ValueError('input measurements')
    k=[None]*48
    for slots in GROUPS:
        blocks=[(s,) for s in slots]
        if shared and slots==GROUPS[0]:
            blocks=[(s,s+12,s+24) for s in range(6,18)]
        states={0:(0.,())}
        for block in blocks:
            nxt={}
            for work,(loss,decisions) in sorted(states.items()):
                for i,w in enumerate(WIDTHS):
                    key=work+w*len(block)
                    score=loss+(0. if w==8 else sum(cost[s][i] for s in block))
                    value=score,(*decisions,w)
                    if key not in nxt or value<nxt[key]:
                        nxt[key]=value
            states=nxt
        decisions=states[6*len(slots)][1]
        for block,w in zip(blocks,decisions,strict=True):
            for s in block:k[s]=w
    validate(k)
    return k


def all_plans(costs):
    fixed=[6]*48
    mass=plan(costs['mass'])
    error=plan(costs['error'])
    shared=plan(costs['sensitivity'],True)
    visit=plan(costs['sensitivity'])
    other=visit[:6]+visit[18:42]+visit[6:18]+visit[42:]
    return dict(zip(ARMS,[fixed,fixed,mass,error,shared,visit,other],strict=True))


def encode(width,unbiased):
    validate(width)
    header=b'W15'+bytes([1,int(unbiased),48,1,0])
    body=header+bytes(width)
    return body+sha256(body).digest()


def decode(packet):
    width=list(packet[8:-32])
    unbiased=bool(packet[4])
    if packet!=encode(width,unbiased):
        raise ValueError('corrupt width program')
    return width,unbiased
