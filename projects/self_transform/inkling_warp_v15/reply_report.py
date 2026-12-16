"""Cross-check every prompt byte before measuring the added code intervention."""
from recount import RAW,ST14,digest,logits,base,read,require,score
import json,sys


def report(label):
    trials=lambda n:list(map(json.loads,(RAW/(n+'.jsonl')).read_text().splitlines()))
    source=trials('onset01')
    data=trials(label)
    def one(event,arm=None):
        x,=[v for v in data if v['event']==event and v.get('arm')==arm]
        return x
    require(data[-1]==one('complete') and data[-1]['seconds']<24*60 and data[-1]['peak']<52*2**20,'limits')
    require(one('runtime')['threads']==6 and one('runtime')['manifest']==source[0]['manifest'],'environment')
    require(one('open')['model']==base and one('open')['logits']==logits,'reference')
    plan=one('plan')
    require(plan['value']==digest(RAW.parent/'value.bin') and plan['e101']==digest(ST14/'task_packets/rank1.bin'),'program')
    batches=lambda rs,a:[v for v in rs if v.get('arm')==a and v['event']=='batch']
    ref=batches(source,'literal')
    require(len(ref)==2,'base')
    print('# Add an outgoing edit to an ordinary declaration')
    print('\nWins and losses are relative to the corresponding ordinary start, before any formatting repair.')
    print('\n| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    totals=[]
    for a in ('smallheader','fullheader','fullfn','smallfn'):
        expected='literal' if a.endswith('fn') else 'header'
        before=read(RAW/f'onset01_{expected}.score.json')
        outcome=score(label,one,a,before)
        active=one('active',a)
        require(active['sha']==logits and active['kept']==15,'base facts')
        bs=batches(data,a)
        require([b['index'] for b in bs]==[0,1],'partitions')
        for b,r in zip(bs,ref,strict=True):
            require(all(b[k]==r[k] for k in ('first','prior','history','nodes','beginnings','cache')),'prompt')
        q=one('decode',a)
        forced=sum(b['specified'] for b in bs)
        require(forced==(16 if expected=='literal' else plan['prefix']),'prefix length')
        require(sum(v['tokens'] for v in outcome['items'].values())==q['inputs']+16==sum(v['issued'] for v in bs),'inputs')
        require(q['applications']==q['steps']*(48 if a.startswith('small') else 108),'site count')
        totals.append((a,forced,q['inputs'],q['applications'],sum(b['decode'] for b in bs)))
    print('\n| Arm | Supplied tokens | Later inputs | Batched corrections | Incremental s |')
    print('|---|---:|---:|---:|---:|')
    for a,n,r,c,t in totals:
        print(f'| {a} | {n} | {r} | {c} | {t:.2f} |')
    print(f"\nAll prompt states and first logits matched the unmodified run. CPU wall {data[-1]['seconds']:.1f} s.")


if __name__=='__main__':
    report(sys.argv[1])
