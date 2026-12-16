"""Trace verification and activation depth table, using only committed receipts."""
import sys
import json
from itertools import product
from desks import DESKS
from field_data import FILE
from recount import RAW,base,logits,require,read

DEPTH=(6,18,30,42)


def audit(label):
    log=list(map(json.loads,(RAW/(label+'.jsonl')).read_text().splitlines()))
    rt,load,opened,study,*b,undo,last=log
    require(rt['event']=='runtime' and rt['threads']==6 and load['event']=='loaded','environment')
    require(opened['event']=='open' and (opened['model'],opened['logits'])==(base,logits),'checkpoint')
    require(study['event']=='study' and study['depths']==list(DEPTH) and
            study['layout']=='4e66fdadcd9ea18bf5adb9fa5cee296866a365517b592c4887ace92ab97ffe8a','layout')
    require(undo['event']=='restored' and undo['model']==base and undo['sha']==logits,'undo')
    require(last['event']=='complete' and last['peak']<52*2**20 and last['seconds']<1200,'cap')
    require(last['digests']['48']==FILE and sum(q['positions'] for q in b)==last['positions']==3284,'full state')
    require(len(b)==24 and [q['index'] for q in b]==list(range(24)),'batches')
    for q in [*b,last]:
        require(set(q['digests'])==set(map(str,(*DEPTH,48))) and
                all(len(v)==64 for v in q['digests'].values()),'taps')
    return b,last['digests']


def report(label):
    b,h=audit(label)
    domain={r['id']:r['desk'] for r in read(RAW/'desk-text.json')['rows'][0]['outputs']}
    full=read(RAW/'ranges.json')
    ctrl={u for u,a,f,v,_ in full[1]['rows'] if a and f}
    require(len(ctrl)==60,'full readout')
    here=[{k for k,t in domain.items() if t==d} for d in DESKS]
    print('# Complete assistant calls by reading depth')
    print(f"\n{len(b)} shared prompt trees, {sum(r['nodes'] for r in b):,} nodes. Gains and losses compare with full linked scoring.")
    print('\n| Blocks | Link | Actions | Values | Fields | Complete | Won | Lost | '+' | '.join(DESKS)+' |')
    print('|---:|:---|'+'---:|'*12)
    options=[]
    best=[0]*len(DESKS)
    trial=read(RAW/'read_grade.json')+[dict(depth=48,**r) for r in full]
    for (depth,link),r in zip(product((*DEPTH,48),(0.,.5)),trial,strict=True):
        rows=r['rows']
        require((depth,link)==(r['depth'],r['link']) and r['bytes']==2413290 and
                len(r['sha'])==64 and len(rows)==len(domain)==128 and {x[0] for x in rows}==domain.keys(),'program')
        require(all(a in (0,1) and f in (0,1) and f<=v<=1 and len(k)==64 for _,a,f,v,k in rows),'grade')
        a,f,v=({x[0] for x in rows if x[i]} for i in (1,2,3))
        s=a&f
        dist=[len(s&g) for g in here]
        if depth<48:best=[max(x,y) for x,y in zip(best,dist)]
        if depth<=30 and link and len(s)>=60 and all(len(s&g)+1>=len(ctrl&g) for g in here):
            options.append(depth)
        fields=[depth,'yes' if link else 'no',len(a),len(v),len(f),len(s),len(s-ctrl),len(ctrl-s),*dist]
        print('|',' | '.join(map(str,fields)),'|')
    n=sum(k*5>=4*len(g) for k,g in zip(best,here))
    print(f'\nWith hindsight, the best fixed earlier choice per desk reaches 80% on {n} of six.')
    print(f'Earliest eligible depth {min(options)}.' if options else 'Close unconditional early reading under this rule.')


if __name__=='__main__':
    report(sys.argv[1])
