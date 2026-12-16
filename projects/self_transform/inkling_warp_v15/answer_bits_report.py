"""Recompute the compact tagger screen with no dependencies on features or labels."""
from itertools import product
import json
from desks import DESKS
from recount import RAW,require,read


def panel():
    methods=['float','sign','balanced','ternary']
    expected=product((192,256),(False,True),methods)
    truth={q['id']:q['desk'] for q in read(RAW/'desk-text.json')['rows'][0]['outputs']}
    for r,(n,h,m) in zip(map(json.loads,(RAW/'answer-bits.jsonl').read_bytes().splitlines()),expected,strict=True):
        require((r['n'],r['look'],r['method'])==(n,h,m),'plan')
        a,b=set(),set()
        seen=set()
        sizes=[]
        for d,q in zip(DESKS,r['outputs'],strict=True):
            require(q['desk']==d and len(q['packet'])==64,'group')
            require(len(q['records'])==4*len(DESKS[d].split()),'population')
            sizes.append(q['size'])
            for uid,aa,bb,answer in q['records']:
                require(len(answer)==64 and truth[uid]==d and uid not in seen,'case')
                require(aa in (0,1) and bb in (0,1),'indicator')
                seen.add(uid)
                if aa:a.add(uid)
                if bb:b.add(uid)
        require(seen==truth.keys() and (m=='float' or max(sizes)<=16384),'coverage')
        if m=='sign':raw=r['error']
        if m=='balanced':require(all(0<=x<=y+1e-8 for x,y in zip(r['error'],raw,strict=True)),'descent')
        yield f"{n}-{'context' if h else 'plain'}-{m}",a,b,sizes,r


def report():
    print('# Complete call score from one ordinary prefix pass\n')
    print('| Setting | Actions | Fields | Complete | Max B per desk | Six desks B | Quadratic error | Flips |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    measures={}
    for key,a,b,s,r in panel():
        print(f"| {key} | {len(a)} | {len(b)} | {len(a&b)} | {max(s):,} | {sum(s):,} |"
              f" {sum(r['error']):.2f} | {sum(r['flips']):,} |")
        measures[key]=a&b
    print('\n| Setting | Gained vs sign | Lost vs sign | Gained vs ternary | Lost vs ternary | Gained vs float | Lost vs float |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for name,hit in measures.items():
        if name.endswith('-balanced'):
            values=[]
            for m in ('sign','ternary','float'):
                other=measures[name.rsplit('-',1)[0]+'-'+m]
                values.extend((len(hit-other),len(other-hit)))
            print('|',name,'|',' | '.join(map(str,values)),'|')
    print('\nA setting is a global choice. The correct domain is supplied in every case.')


if __name__=='__main__':
    report()
