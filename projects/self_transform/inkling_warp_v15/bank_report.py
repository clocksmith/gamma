"""Recount decoding restricted to 170 available experts."""
from hashlib import sha256
import json
import sys
from bank_plan import ARMS, LIDS, choose, parse, placement
from recount import base,logits,RAW,read,require,score,digest
from width_plan import BASE


def report(name):
    log=lambda n:[json.loads(x) for x in (RAW/(n+'.jsonl')).read_text().splitlines()]
    rows=log(name)
    ref=log('breadth01')
    def one(event,arm=None):
        x,=[q for q in rows if q['event']==event and q.get('arm')==arm]
        return x
    require(one('runtime')['threads']==6 and one('runtime')['manifest']==ref[0]['manifest'],'model')
    require(one('open')['model']==base and one('open')['logits']==logits,'loaded')
    full=one('complete')
    require(full==rows[-1] and full['peak']<52*2**20 and full['seconds']<45*60,'cap')
    data=one('allocation')
    n=data['steps']
    traces=[q for q in rows if q['event']=='capture']
    require([q['index'] for q in traces]==list(range(4)) and sum(q['positions'] for q in traces)==n,'fit')
    require(all(sum(v)==8*n for v in data['counts']),'coverage')
    require(data['specialist']==BASE==digest(RAW/'breadth01_attention1.bin'),'reference')
    banks=choose(data['counts'])
    plan,size=placement(banks)
    require(len(plan)==170 and size==1078686720,'bank size')
    require(one('restored','fit')['model']==base and one('restored','fit')['sha']==logits,'cleanup')
    facts,=[x for x in ref if x['event']=='active' and x['arm']=='attention1']
    def prefix(logs,arm):
        return [(q['index'],q['n'],q['nodes'],q['first_logits']) for q in logs
                if q['event']=='batch' and q['arm']==arm]
    origin=prefix(ref,'attention1')
    require(len(origin)==2,'prefills')
    print('# Can decoding stay inside a fixed expert bank?')
    print(f"\nThe expert bank holds {size:,} bytes. {n} goal positions for calibration. "
          f"Recorded tensors {data['recording']:,} B. Setup through calibration {data['seconds']:.2f} s.")
    print('\n| Layer | Experts | Original top eight retained % | Four | Eight | Pooled | Individual |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    layers=[q for q in rows if q['event']=='layer']
    require([x['layer'] for x in layers]==list(LIDS),'layers')
    for b,r in zip(banks,layers,strict=True):
        require(len(b)==r['rows'] and r['positions']==n and 0<=r['hits']<=8*n and r['norm']>0,'support')
        vals=' | '.join(f"{v/r['norm']:.4f}" for v in r['residual'])
        print(f"| {r['layer']} | {len(b)} | {100*r['hits']/(8*n):.2f} | {vals} |")
    print('\nResiduals are summed squared errors divided by the original mixture energy in that layer. Lower is better.')
    print('\n| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    grades={}
    for a in ARMS:
        active=one('active',a)
        b=(RAW/f'{name}_{a}.bin').read_bytes()
        k,group,_=parse(b)
        require(k==a and group==banks and len(b)==active['size'] and
                active['packet']==sha256(b).hexdigest() and active['resident']==size,'packet')
        require(active['sha']==facts['sha'] and active['kept']==15 and prefix(rows,a)==origin,'prefill')
        stats=one('closed',a)
        run=one('decode',a)
        require(run['count']==16 and stats['calls']%48==0 and stats['late']==12*(run['tokens']-16)
                and stats['late']>0 and 0<=stats['hits']<=8*stats['late'],'budget')
        grade=score(name,one,a,read(RAW/'breadth01_attention1.score.json'))
        grades[a]=grade['totals']['pass_native']
    print('\n| Arm | B with specialist | Generation inputs | Top eight retained % | Decode s | Full check s |')
    print('|---|---:|---:|---:|---:|---:|')
    for a in ARMS:
        r=one('closed',a)
        print(f"| {a} | {12360+one('active',a)['size']:,} | {r['late']//12} | {100*r['hits']/(8*r['late']):.2f} "
              f"| {one('decode',a)['decode']:.2f} | {r['seconds']:.2f} |")
    pick=next((a for a in ARMS if grades[a]==16),'none')
    print(f"\nFirst eligible for a physical check: {pick}. Individual gains clear the two-function gap: "
          f"{'yes' if grades['individual']==16 and max(grades[a] for a in ARMS[:-1])<=14 else 'no'}.")
    print(f"\nElapsed {full['seconds']:.2f} s. Peak RSS {full['peak']:,} KiB. "
          'Full checks include factual probes, prefill, generation and recovery. Facts test prefill only. '
          'CPU simulation performs no GPU uploads and evaluates eight experts even for four.')


if __name__=='__main__':
    report(sys.argv[1])
