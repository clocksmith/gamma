"""Verify the causal boundary, packet reuse and decision to stop."""
import json
import sys
from recount import RAW,base,logits,require,read,digest,score

NAMES=('blend01_calibrated','orders01_logit2','orders01_logit3')


def report(first,second):
    def records(label):
        return list(map(json.loads,(RAW/(label+'.jsonl')).read_text().splitlines()))
    prior=records('onset01')
    expected=[r for r in prior if r.get('arm')=='literal' and r['event']=='batch']
    require(len(expected)==2,'reference')
    packets=list(digest(RAW/(v+'.bin')) for v in NAMES)
    wins=[]
    kept=[]
    wall=0
    print('# A specialist which first acts at the last prompt position')
    print('\nChanges are relative to the corresponding expert program active throughout.')
    print('\n| Fit | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for label,part in ((first,'1'),(second,'23')):
        if part=='23' and (len(wins[0])<12 or kept[0]!=15):
            require(label=='-','budget')
            break
        if label=='-':raise ValueError('missing repeat')
        rows=records(label)
        def one(event,arm=None):
            x,=[r for r in rows if r['event']==event and r.get('arm')==arm]
            return x
        plan=one('plan')
        require(plan['group']==part and plan['packets']==packets,'inputs')
        require(one('runtime')['threads']==6 and one('open')['model']==base and one('open')['logits']==logits,'model')
        require(one('complete')==rows[-1] and rows[-1]['seconds']<600*len(part) and rows[-1]['peak']<52*2**20,'budget')
        wall+=rows[-1]['seconds']
        for k in part:
            arm='turn'+k
            old=read(RAW/(NAMES[int(k)-1]+'.score.json'))
            r=score(label,one,arm,old)
            batches=[r for r in rows if r['event']=='batch' and r.get('arm')==arm]
            for b,e in zip(batches,expected,strict=True):
                require(all(b[j]==e[j] for j in ('prior','cache','index','nodes')) and not b['specified'],'history')
            tally=one('decode',arm)
            n=sum(x['tokens'] for x in r['items'].values())
            require(n==sum(b['issued'] for b in batches) and tally['steps']%48==0 and
                    tally['decode']==n-16 and tally['prompt']==32 and tally['rows']==24*(16+n),'coverage')
            wins.append({v for v,q in r['items'].items() if q['pass_native']})
            kept.append(one('active',arm)['kept'])
    counts=list(map(len,wins))
    ok=len(wins)==3 and min(counts)>=12 and max(counts)-min(counts)<=2 and min(kept)==15
    print(f'\nNative {counts}, retained {kept}, common successes {len(set.intersection(*wins))}.')
    print(f"\nEarlier history matched. Additional CPU run {wall:.1f} s. {'Eligible for other tasks.' if ok else 'Stop this schedule.'}")


if __name__=='__main__':
    report(*sys.argv[1:])
