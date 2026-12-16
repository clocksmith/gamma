"""Check the frozen calibration and gate all three orders, without private predictions."""
from hashlib import sha256
import json
import sys
from factors import GRID,MODEL
from offset_code import encode
from paths_report import parse,heading
from recount import RAW,base,logits,read,require

OLD=('both','order','blend','byte','calibrated')


def report(label,first):
    arms=('logit2','logit3')
    heading('Replicating the pre-sigmoid offsets')
    ev,get,score=parse(label,arms)
    require(ev[-1]['seconds']<75*60 and ev[-1]['peak_kib']<52*2**20,'budget')
    rows=[json.loads(x) for x in (RAW/f'{first}.jsonl').read_text().splitlines()]
    def old(event):
        r,=[x for x in rows if x['event']==event and x.get('arm')=='calibrated']
        return r
    r=read(RAW/f'{first}_calibrated.score.json')
    require(r['sha256']['predictions']==old('decode')['sha'],'first grade')
    first_count=sum(int(q['pass_native']) for q in r['items'].values())
    require(first_count>=12 and old('active')['kept']==15,'entry')
    tr,=[x for x in rows if x['event']=='treatment']
    require(get('study')['origin']==tr['source']==MODEL and tr['inputs']==get('study')['inputs'],'contract')
    print('\n| Arm | Step | Order gain | Mixture gain | Selected loss | Fit + select + evaluate s |')
    print('|---|---:|---:|---:|---:|---:|')
    counts=[first_count]
    roots=set()
    for arm in arms:
        init=get('initialize',arm)
        require(init['seed']==151900+int(arm[-1]) and init['kind']=='logit' and init['neutral'],'order')
        updates,validation,grid=([q for q in ev if q.get('arm')==arm and q['event']==k]
                                 for k in ('update','validation','grid'))
        require([x['step'] for x in updates]==list(range(1,17)) and
                [x['step'] for x in validation]==[8,16] and len(grid)==len(GRID),'all steps')
        require(init['initial']==updates[0]['packet'] and validation[0]['packet']==updates[8]['packet'],'link')
        require(updates[0]['adjoint_check']['relative']<1.e-4 and all(v['gradient']>0 for v in updates),'VJP')
        roots.update(q['original'] for q in updates+validation)
        best=min((x['loss'],x['step'],x['packet']) for x in validation)
        selected=get('selected',arm)
        source=(RAW/f'{label}_{arm}float.bin').read_bytes()
        require(best==(selected['loss'],selected['step'],sha256(source).hexdigest())
                and selected['packet']==best[-1],'selected')
        for i,(q,pair) in enumerate(zip(grid,GRID,strict=True)):
            payload=encode(source,*pair)
            require(q['index']==i and (q['order'],q['blend'])==pair and
                    q['packet']==sha256(payload).hexdigest(),'quantized trial')
        loss,i=min((q['loss'],q['index']) for q in grid)
        q=get('active',arm)
        require((RAW/f'{label}_{arm}.bin').read_bytes()==encode(source,*GRID[i])
                and (q['order'],q['blend'])==GRID[i] and q['packet']==grid[i]['packet'],'chosen')
        restore=get('restored',arm+'fit')
        require((restore['sha'],restore['model'])==(logits,base),'post fit')
        close=get('closed',arm)
        require(close['calls']>48 and close['calls']%48==0 and close['rows']>0,'active')
        print(f"| {arm} | {best[1]} | {q['order']} | {q['blend']} | {loss:.6f} | {close['seconds']:.2f} |")
        counts.append(score[arm][0])
    require(len(roots)==1,'base')
    facts=[old('active')['kept']]+[get('active',a)['kept'] for a in arms]
    passed=min(counts)>=12 and max(counts)-min(counts)<=2 and min(facts)==15
    print(f"\nAcross the three orders, native {counts} and facts {facts}. "
          f"Robustness screen {'passed' if passed else 'failed'}.")
    print(f"\nTwo additional orders took {ev[-1]['seconds']:.2f} s, peak {ev[-1]['peak_kib']:,} KiB.")


if __name__=='__main__':
    report(*sys.argv[1:])
