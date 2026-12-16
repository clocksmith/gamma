"""Recount paired exactness on four fitting folds. Never load the fitting text here."""
from pathlib import Path
import sys
import json
from desk_report import RAW
from recount import require,base,logits

DEPTHS=(6,48)
VIEWS=('first','again','difference')
LAYOUT='4e66fdadcd9ea18bf5adb9fa5cee296866a365517b592c4887ace92ab97ffe8a'


def audit(label):
    a,b,c,s,*steps,end,z=map(json.loads,(RAW/(label+'.jsonl')).read_bytes().splitlines())
    require(a['event']=='runtime' and a['threads']==6 and b['event']=='loaded','runtime')
    require(c['event']=='open' and c['model']==base and c['logits']==logits,'model')
    require(s['event']=='study' and s['depths']==list(DEPTHS) and s['layout']==LAYOUT,'study')
    require([q['index'] for q in steps]==list(range(16)) and all(q['event']=='step' for q in steps),'order')
    require(sum(q['nodes'] for q in steps)==6008 and max(q['nodes'] for q in steps)==429,'work')
    require(end['event']=='restored' and end['model']==base and end['sha']==logits,'undo')
    require(z['event']=='complete' and z['count']==sum(q['positions'] for q in steps)==2172 and
            z['peak']<52*2**20 and z['seconds']<1800,'cap')
    return steps,z


def table(label):
    steps,z=audit(label)
    rows=json.loads((RAW/(label+'.folds.json')).read_bytes())
    require(len(rows)==24,'fits')
    ids=None
    print('# Two readings of the same 256 support inputs\n')
    print('| Depth | View | Actions | Values | Fields | Complete | Won | Lost | Correct in each fold |')
    print('|---:|---|---:|---:|---:|---:|---:|---:|---|')
    best=0
    for d in DEPTHS:
        for v in VIEWS:
            a=[q for q in rows if q['depth']==d and q['view']==v]
            require([q['fold'] for q in a]==list(range(4)) and all(len(q['marks'])==64 and
                    q['bytes']<=2413290 and len(q['sha'])==64 for q in a),'folds')
            flat=[u for q in a for u in q['marks']]
            here=[k for k,*_ in flat]
            if ids is None:ids=here
            require(here==ids and len(set(here))==256,'identities')
            require(all(len(k)==len(h)==64 and 0<=f<=t<=1 and o in (0,1) and c==o*f
                        for k,o,t,f,c,h in flat),'counts')
            totals=[sum(x[i] for x in flat) for i in [1,2,3,4]]
            solved={k for k,o,t,f,c,h in flat if c}
            if v=='first':prior=solved
            counts=[sum(x[4] for x in q['marks']) for q in a]
            stats=[d,v,*totals,len(solved-prior),len(prior-solved),', '.join(map(str,counts))]
            print('|',' | '.join(map(str,stats)),'|')
            if v!='first' and len(solved)>=len(prior)+26:best=max(best,len(solved))
    print('\nVisits with exact first-reading hashes before storage, out of 16 batches')
    for d in DEPTHS:
        matches=sum(q['digests'][str(d)]['input']==q['digests'][str(d)]['original'] for q in steps)
        print(f'\n* Depth {d} had {matches}.')
    print(f"\nFull capture {z['seconds']:.2f} s and {z['peak']:,} KiB peak RSS. 6,008 prompt nodes including the second copies.")
    print('Advance to open evaluation.' if best>=160 else 'Stop at fitting folds.')


if __name__=='__main__':
    table(sys.argv[1])
