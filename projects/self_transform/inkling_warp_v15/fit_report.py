"""Replay the disjoint-site and router screens using only published artifacts."""
from pathlib import Path
from hashlib import sha256
import struct
import sys

from paths_report import heading, parse
from recount import require, RAW, ST14, read

KINDS=('attention','middlekv','gate','down','bias','intbias','logit')
SIZES=dict(zip(KINDS,[12360,6792,2568,13960,12328,3160,12328]))
ARMS={
    'breadth':'attention1 attention2 attention3 gate1 middlekv1 down1',
    'router':'bias1 intbias1 repeat1 bias2 intbias2 bias3 intbias3 logit1',
    'ordinary':'base2 shots2',
    'exitrefit':'refit2',
}


def replay(name,phase):
    arms=ARMS[phase].split()
    heading('Fresh circuit fits' if phase=='breadth' else 'Selection and logit tables'
            if phase=='router' else 'Two-pass controls')
    events,get,score=parse(name,arms)
    study=get('study')
    require(study['phase']==phase and
            study['arms']==[a for a in arms if not a.startswith(('int','repeat'))],'phase')
    anchors={f:h for h,f in map(str.split,(ST14/'TASKS.sha256').read_text().splitlines())}
    require(len(study['inputs'])==5 and all(anchors[k]==v for k,v in study['inputs'].items()),'manifest')
    require(events[-1]['peak_kib']<52*2**20,'memory')
    print('\n| Arm | Packet B | FP32 data B | Best step | Validation loss | Decode incl. prefill s | Peak cache B |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    roots=set()
    for a in arms:
        act,done,gen=get('active',a),get('closed',a),get('decode',a)
        kind=act['kind']
        require(act['passes']==(2 if phase in ('ordinary','exitrefit') else 3),'schedule')
        require(done['peak_kib']<=events[-1]['peak_kib'] and gen['count']==16,'resources')
        step=loss='–'
        if phase=='ordinary':
            require(act['bytes']==0 and act['tensor_bytes']==0,'unexpected adapter')
        else:
            p=(RAW/(name+'_'+a+'.bin')).read_bytes()
            h=sha256(p).hexdigest()
            require(len(p)==act['bytes']==SIZES[kind] and h==act['sha_packet'],'program')
            require(struct.unpack('<4sBBH',p[:8])==(b'S15P',KINDS.index(kind),act['passes'],len(p)-40)
                    and sha256(p[:-32]).digest()==p[-32:],'framing')
            if a in study['arms']:
                init=get('initialize',a)
                require(init['kind']==kind and init['bytes']==len(p) and init['neutral']==(phase!='exitrefit'),'init')
                seed=151901 if phase=='exitrefit' else 151900+int(a[-1])
                require(init['seed']==seed and init['initial']!=h,'seed')
                steps=[q for q in events if q['event']=='update' and q['arm']==a]
                valid=[q for q in events if q['event']=='validation' and q['arm']==a]
                require([q['step'] for q in steps]==list(range(1,17)) and
                        [q['step'] for q in valid]==[8,16],'trajectory')
                require(steps[0]['adjoint_check']['relative']<1.e-4 and
                        all(q['gradient']>0 and q['parts'][-1]>0 for q in steps),'gradient')
                roots.update(q['original'] for q in steps+valid)
                require(steps[0]['packet']==init['initial'] and valid[0]['packet']==steps[8]['packet'],'timeline')
                value,step,best=min((q['loss'],q['step'],q['packet']) for q in valid)
                r=get('selected',a)
                require((r['loss'],r['step'],r['packet'])==(value,step,best) and best==h,'selection')
                loss=f'{value:.5f}'
            if kind in ('gate','down','intbias','bias','logit'):
                require(done['orders'] and done['calls']>48 and done['calls']%48==0,'order trace')
        print(f"| {a} | {act['bytes']:,} | {act['tensor_bytes']:,} | {step} | {loss} | "
              f"{gen['seconds']:.2f} | {gen['cache']:,} |")
    require(len(roots)==int(phase!='ordinary'),'base')
    def eligible(a,n):
        return score[a][0]>=n and get('active',a)['kept']==15
    if phase=='breadth':
        scores=[score[a][0] for a in arms[:3]]
        span=max(scores)-min(scores)
        q=span<=2 and all(eligible(a,12) for a in arms[:3])
        k=eligible('middlekv1',12)
        r=eligible('gate1',12)
        d=eligible('down1',12)
        count=int(q or k)+int(r)+int(d)
        print(f'\nThree attention seeds span {span} requests. Distinct qualifying site sets {count}. '
              'Recurrent K/V is nested inside Q/K/V. Both together count once.')
    if phase=='router':
        for event,key in (('active','sha'),('decode','sha'),('closed','orders'),('active','sha_packet')):
            require(get(event,'bias1')[key]==get(event,'repeat1')[key],'bias replay')
        scores=[score['bias'+str(i)][0] for i in range(1,4)]
        quality=all(eligible('bias'+str(i),8) for i in range(1,4))
        print(f'\nSelection-only FP32 range {min(scores)} to {max(scores)} of 16. '
              f"Quality screen {'passed' if quality else 'failed'}. Repeat matched tokens, "
              'factual logits and all recorded ordered top-eight selections.')
    print(f"\nWall {events[-1]['seconds']:.2f} s. Peak RSS {events[-1]['peak_kib']:,} KiB. "
          'Single engineering clocks include routing measurements on expert arms. '
          'No timing qualification follows from these values.')


if __name__=='__main__':
    replay(*sys.argv[1:])
