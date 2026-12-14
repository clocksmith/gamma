"""Publish the attainable prices, compact decoder bodies and all group comparisons."""
import json, sys
from pathlib import Path
from math import prod

EXPECTED={2:[1048,1776],3:[1514,3368],4:[2213,6544]}
GROUP=('C16','C8 × C2','C4 × C4','C4 × C2 × C2','C2 × C2 × C2 × C2','Conditional quarter turns')
def check(v):
    if not v:raise ArithmeticError('broken finite comparison')
def packed(seq):
    check(all(0<=x<16 for x in seq))
    return bytes(seq[i]+16*(seq[i+1] if i+1<len(seq) else 0) for i in range(0,len(seq),2))
def load():
    classes=json.loads(Path('classes.json').read_bytes())
    counts=json.loads(Path('counts.json').read_bytes())
    check(len(classes)==3 and sorted(counts)==list('012345'))
    return classes,counts
def realization():
    # Two ordinary pair phases followed by two conditional quarter turns.
    classes,_=load()
    out={}
    for a in classes:
        t=a['t']
        widths=[2]*(4-t)+[3]*t
        k=[prod(widths[:i]) for i in range(4)]
        turns=[]
        check(a['points']==len(a['code'])==prod(widths))
        for i,y in enumerate(a['code']):
            x=[i//f%n for f,n in zip(k,widths)]
            turns.append((y%4-x[0]-2*x[1])%4+4*((y//4-x[2]-2*x[3])%4))
        data=packed(turns)
        for i,y in enumerate(a['code']):
            word=data[i//2]>>(4*(i%2))&15
            entry=[i//f%n for f,n in zip(k,widths)]
            results=[]
            for j in range(2):
                r=complex(0,1)**(entry[j*2]+2*entry[j*2+1])
                r*=complex(0,1)**((word>>(2*j))&3)
                results.append([1,1j,-1,-1j].index(r))
            check(results[0]+4*results[1]==y)
        out[t]=dict(packing='low nibble first, first pair in low bits',shape=widths,bytes=len(data),turns=data.hex())
    return out
def pair(v):
    return ' / '.join(map(str,v))
def report():
    classes,counts=load()
    decoder=realization()
    print('# Full-rate four-coordinate movement\n')
    print('Each entry U / M counts changed words over all sixteen messages and all starts. '
          'For M, weight a start with j middle ternary positions by 2^j. '
          'Divide by the denominators for changes per four-bit message. Lower is better.')
    print('\n| Ternary coordinates | Label classes | Profiles | Denominators U / M | Minimum U / M | Mean U / M | Rotation table bytes |')
    print('|---:|---:|---:|---:|---:|---:|---:|')
    for r in classes:
        t=r['t'];den=[16*2**(4-t)*k**t for k in (3,4)]
        check(r['bound']==EXPECTED[t])
        mean=pair([format(a/b,'.6f') for a,b in zip(r['bound'],den)])
        print(f"| {t} | {r['partitions']:,} | {len(r['profiles'])} | {pair(den)} | {pair(r['bound'])} | {mean} | {decoder[t]['bytes']} |")
    print('\n## Restricted optima\n')
    print('Powers use one generator per position. Free contributions allow each endpoint an independent choice. '
          'Each optimum minimizes the stated column separately. The unrestricted table above attains both minima at once.')
    print('\n| Decoder | 2 ternary | 3 ternary | 4 ternary |')
    print('|---|---:|---:|---:|')
    def line(label,x):
        check(len(x)==3 and all(v>=b for a,r in zip(x,classes) for v,b in zip(a,r['bound'])))
        print('| '+label+' | '+' | '.join(pair(row) for row in x)+' |')
    line('Parity',[[32*2**(4-t)*k**t for k in (3,4)] for t in (2,3,4)])
    line('Independent pairs',[r['pairs'] for r in classes])
    for s,name in enumerate(('powers','free')):
        z=[[counts[str(j)]['shapes'][str(t)][str(s)]['best'] for t in (2,3,4)] for j in range(6)]
        for g,r in zip(GROUP,z):line(g+', '+name,r)
        lowest=[[min(z[g][t][a] for g in range(5)) for a in (0,1)] for t in range(3)]
        line('Best abelian, '+name,lowest)
    line('Joint table',[r['bound'] for r in classes])
    print('\n## Enumeration counts\n')
    print('Ordered functions with the reference contributions normalized to identity, before arbitrary final relabeling. '
          'The free class includes the powers. Abelian groups use one placement of the ternary positions. '
          'The conditional product includes every such placement. The last column is the number of normalized representatives '
          'scored separately in the second program over the three shapes.')
    print('\n| Group | Two, powers / free | Three, powers / free | Four, powers / free | Representatives |')
    print('|---|---:|---:|---:|---:|')
    for j,name in enumerate(GROUP):
        r=counts[str(j)]
        cells=[pair([format(r['shapes'][str(t)][str(a)]['total'],',') for a in (0,1)]) for t in range(2,5)]
        print('| '+name+' | '+' | '.join(cells)+f" | {r['tested']:,} |")
    print('\nAll three conditional tables together take '+str(sum(z['bytes'] for z in decoder.values()))+
        ' bytes with separate byte alignment. Explicit decoder lengths only. No model, site metadata, '
        'processor code, lookup acceleration or weight recovery data are included.')
if __name__=='__main__':
    if sys.argv[1:]==['--turns']:print(json.dumps(realization(),indent=2,sort_keys=True))
    elif not sys.argv[1:]:report()
    else:raise SystemExit('pass --turns to get packed phase instructions')
