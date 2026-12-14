"""Order is independent of fitted scores. A workload record covers a whole walk."""
from hashlib import sha256
from itertools import product

N=25
ARMS=('paired','float','byte')
EVEN=('A','AB','B','')
ODD=('B','BA','A','')
COMMANDS=('', 'A','AB','B','BA')


def mapping(skills):
    if list(skills)==['channel','state']:return [('both','channel'),('both','state')]
    if list(skills) not in (['channel'],['state']):raise ValueError('active set')
    return [('both',skills[0]),('turn',skills[0])]


def requests(dev):
    if len(dev)!=64 or len({r['sha'] for r in dev})!=64:raise ValueError('cases')
    inputs=[]
    for j in range(4):
        prefix=f'IW12/live/{j}/'
        ordered=sorted(dev,key=lambda r:sha256((prefix+r['sha']).encode()).digest())
        inputs.append([r['index'] for r in ordered[:N]])
    return inputs


def stream(dev):
    req=requests(dev)
    for k in range(N):
        start=k%3
        for arm in ARMS[start:]+ARMS[:start]:
            states=ODD if k%2 else EVEN
            yield k,arm,list(zip(states,[ids[k] for ids in req],strict=True))
