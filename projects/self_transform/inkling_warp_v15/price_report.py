"""Check the dynamic expert choice screen. No access to evaluation questions."""
from hashlib import sha256
import json
import sys
from recount import RAW, base, digest, logits, read, require, score
from width_plan import BASE

ARMS=('first','mass','flat','individual','joint')


def report(name):
    events=list(map(json.loads,(RAW/(name+'.jsonl')).read_text().splitlines()))
    def get(what,arm=None):
        v,=[q for q in events if q['event']==what and q.get('arm')==arm]
        return v
    require(events[-1]==get('complete') and events[-1]['seconds']<2100 and
            events[-1]['peak_kib']<52*2**20,'run')
    require(get('runtime')['threads']==6 and (get('open')['model'],get('open')['logits'])==(base,logits),'base')
    require(get('control')['source']==BASE==digest(RAW/'breadth01_attention1.bin'),'source')
    src=list(map(json.loads,(RAW/'breadth01.jsonl').read_text().splitlines()))
    require(get('control')['sha']==next(x['sha'] for x in src if x['event']=='active'
                                       and x['arm']=='attention1'),'reference')
    cal=[q for q in events if q['event']=='calibration']
    require([q['batch'] for q in cal]==list(range(8)) and get('adjoint')['relative']<1e-4,'calibration')
    b=(RAW/f'{name}_price.bin').read_bytes()
    require(len(b)==get('program')['size']==3112 and get('program')['total']==15472,'size')
    require(b[:8]==b'S15Prc01' and sha256(b[:-32]).digest()==b[-32:] and
            sha256(b).hexdigest()==get('program')['sha'] and
            all(1<=x<=127 for x in b[9:-32:2]),'program')
    for a in ('calibration',*ARMS):
        r=get('restored',a)
        require((r['model'],r['sha'])==(base,logits),'recovery')
    ref=read(RAW/'breadth01_attention1.score.json')
    require(ref['totals']['pass_native']==16,'baseline')
    print('# Choosing four experts in the outer layers\n')
    print('| Rule | Facts /15 | Native /16 | Outside first four | Time s |')
    print('|---|---:|---:|---:|---:|')
    gen=[]
    for a in ARMS:
        x=get('active',a)
        n=x['kept']
        require(n==15-len(x['lost']),'retention')
        c=get('closed',a)
        require(c['calls']%48==0 and c['outer']*4==c['positions']==c['chosen']>0,'work')
        require(0<=c['replaced']<=c['chosen'] and (a!='first' or not c['replaced']),'budget')
        ready=sum(r['event']=='decode' and r.get('arm')==a for r in events)
        require(ready==int(n==15),'retention gate')
        native='—'
        if ready:
            gen.append(a)
            native=read(RAW/f'{name}_{a}.score.json')['totals']['pass_native']
        print(f"| {a} | {n} | {native} | {c['replaced']/c['chosen']:.2%} | {c['seconds']:.1f} |")
    print(f"\nCalibration {sum(r['seconds'] for r in cal):.2f} s. All methods keep 336 of 384 expert contributions. "
          "The CPU computes all eight at each visit. A dash marks a retention failure before generation.")
    if gen:
        print('\nCompared to the full first attention program.\n')
        print('| Rule | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |')
        print('|---|---:|---:|---:|---:|---:|---:|')
        for a in gen:
            score(name,get,a,ref)


if __name__=='__main__':
    report(sys.argv[1])
