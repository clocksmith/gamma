"""Reconstruct the exact width choices and check the budget and observed answers."""
from hashlib import sha256
import json
import sys
from recount import base,logits,RAW,read,require,score,digest
from width_plan import all_plans,encode,decode,BASE


def report(name):
    records=list(map(json.loads,(RAW/(name+'.jsonl')).read_text().splitlines()))
    def one(event,arm=None):
        r,=[q for q in records if q['event']==event and q.get('arm')==arm]
        return r
    require(records[-1]==one('complete') and records[-1]['peak_kib']<52*2**20 and
            records[-1]['seconds']<45*60,'run')
    require(one('open')['model']==base and one('open')['logits']==logits,'model')
    require(one('control')['sha']==next(e['sha'] for e in map(json.loads,(RAW/'breadth01.jsonl').read_text().splitlines())
                                      if e['event']=='active' and e['arm']=='attention1'),'full factual replay')
    require(one('adjoint')['relative']<1e-4,'adjoint')
    cal=[r for r in records if r['event']=='calibration']
    require([x['batch'] for x in cal]==list(range(8)),'coverage')
    plan=one('plans')
    require(plan['reference']==BASE==digest(RAW/'breadth01_attention1.bin'),'reference')
    table=all_plans(plan['cost'])
    require(table==plan['plans'],'allocation')
    ref=read(RAW/'breadth01_attention1.score.json')
    require(ref['totals']['pass_native']==16,'reference score')
    for r in [q for q in records if q['event']=='restored']:
        require(r['model']==base and r['sha']==logits,'recovery')
    print('# Spending the same expert budget differently\n')
    print('Expert count by execution slot. The middle three columns visit the same twelve physical layers.\n')
    print('| Arm | Prelude | Visit 1 | Visit 2 | Visit 3 | Tail | Facts /15 | Native /16 |')
    print('|---|---|---|---|---|---|---:|---:|')
    seen={}
    generated=[]
    for a,k in table.items():
        b=encode(k,a=='unbiased')
        require(decode(b)==(k,a=='unbiased') and len(b)==88,'bytes')
        if b in seen:
            other=seen[b]
            require(one('same',a)['as_arm']==other,'alias')
            arm=other
        else:
            arm=a
            seen[b]=a
        action=one('active',arm)
        require(action['digest']==sha256(b).hexdigest() and action['packet']==len(b),'wrong packet')
        kept=action['kept']
        require(kept==15-len(action['lost']),'kept')
        cost=one('closed',arm)
        require(cost['calls']%48==0 and cost['selected']==6*cost['positions'],'budget')
        one('restored',arm)
        got=[x for x in records if x.get('arm')==arm and x['event']=='decode']
        require(len(got)==int(kept==15),'retention gate')
        plain='—'
        if got:
            if a==arm:generated.append(arm)
            plain=read(RAW/f'{name}_{arm}.score.json')['totals']['pass_native']
        fields=[''.join(map(str,k[i:j])) for i,j in zip([0,6,18,30,42],[6,18,30,42,48])]
        print('|',' | '.join([a if a==arm else a+' = '+arm,*fields,str(kept),str(plain)]),'|')
    require(len(seen)==records[-1]['unique'],'count')
    print(f"\nScored {len(generated)} distinct schedules. A dash means an original factual answer changed. "
          f"Calibration used {sum(r['seconds'] for r in cal):.1f} s. Each proposed width program "
          "allocates 288 of 384 expert outputs per position. The CPU computes all 384.")
    if generated:
        print('\nRelative to the full first fit, comparing program text as well as grades.\n')
        print('| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |')
        print('|---|---:|---:|---:|---:|---:|---:|')
        for a in generated:score(name,one,a,ref)


if __name__=='__main__':
    report(sys.argv[1])
