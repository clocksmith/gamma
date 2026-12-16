"""Recount accepted supports, full-path controls and original grader outcomes."""
from math import log
import sys,json
from recount import base,logits,digest,read,score,RAW,ST14,require
from resident_plan import ARMS,build,unpack,UNITS,UNIT


def events(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def pick():
    """Reuse the decision order frozen in RESIDENT.md."""
    src=events(RAW/'resident01.jsonl')
    for phase in ['whole','tail']:
        for method in ARMS:
            a=phase+method
            r,=[x for x in src if x['event']=='active' and x.get('arm')==a]
            if r['kept']!=15:continue
            g=read(RAW/f'resident01_{a}.score.json')
            if g['totals']['pass_native']==16:
                return phase,method,r['packet']
    raise ValueError('no eligible support')


def report(label):
    src=events(RAW/'resident01.jsonl')
    run=events(RAW/(label+'.jsonl'))
    phase,method,expected=pick()
    active=phase+method
    def get(event,arm=None):
        data=src if arm==active else run
        q,=[x for x in data if x['event']==event and x.get('arm')==arm]
        return q
    def verify(arm):
        q=get('restored',arm)
        require(q['model']==base and q['sha']==logits,'recovery')
    finish=get('complete')
    require(run[-1]==finish and finish['seconds']<2400 and finish['peak']<52*2**20,'bounds')
    require(get('runtime')['threads']==6 and run[0]['manifest']==src[0]['manifest'],'model')
    require(get('open')['model']==base and get('open')['logits']==logits,'base')
    q=get('calibrated')
    require((q['phase'],q['method'],q['profile'])==pick(),'input')
    require(q['fresh']==digest(RAW/'breadth01_attention1.bin') and
            q['timed']==digest(ST14/'task_packets/rank1.bin'),'corrections')
    verify('calibration')
    nodes=sum(x['nodes'] for x in run if x['event']=='capture')
    require(nodes==sum(x['nodes'] for x in src if x['event']=='capture'),'input count')
    for i,r in enumerate(q['rankings']):
        n=nodes*(3 if 6<=i<18 else 1)
        require(sum(r['visits']['gain'])==8*n and abs(sum(r['energy']['gain'])-n)<1e-6 and
                abs(sum(r['cover']['gain'])-n*log(9))<1e-6,'curve')
    packets=[RAW/('resident01_'+method+'.bin'),RAW/(label+'_plain.bin')]
    require(list(map(digest,packets))==[expected,q['plain']],'profiles')
    a,b=[unpack(p.read_bytes()) for p in packets]
    require(build(method,q['rankings'])==b,'replication')
    identical=sum(len(set(x)&set(y))*(6 if i<20 else 11) for i,(x,y) in enumerate(zip(a,b,strict=True)))
    print('# Does the choice of calibration program matter?')
    print(f"\nAllocation {method}, phase {phase}. Unadapted calibration {nodes} inputs in {q['seconds']:.2f} s.")
    print(f"Equal expert data {UNIT*UNITS:,} B. Intersection {UNIT*identical:,} B ({100*identical/UNITS:.2f}%).")
    ref={'fresh':('breadth01','attention1'),'timed':('visits01','e101'),'shots':('reference','shots')}
    print('\n| Bank | Program | Retained /15 | Overlap % | Entered generation |')
    print('|---|---|---:|---:|---|')
    chosen=[]
    for p in ('fresh','base'):
        for c in ref:
            arm=active if (p,c)==('fresh','fresh') else p+c
            file,tag=ref[c]
            archive=RAW if c!='shots' else ST14/'receipts'
            reference=events(archive/(file+'.jsonl'))
            g=read(archive/((file+'_' if c!='shots' else '')+tag+'.score.json'))
            expectedrow=logits if c=='shots' else next(x['sha'] for x in reference
                    if x['event']=='active' and x.get('arm')==tag)
            orig=[x['first_logits'] for x in reference if x['event']=='batch' and x['arm']==tag]
            require(g['totals']['pass_native']==16 and g['sha256']['predictions']==next(x['sha'] for x in reference
                        if x['event']=='decode' and x['arm']==tag),'control')
            data=src if arm==active else run
            verify(arm)
            entry=get('active',arm)
            require(entry['packet']==(expected if p=='fresh' else q['plain']) and
                    entry['kept']==15-len(entry['lost']),'active')
            made=entry['kept']==15
            if phase=='tail':
                require(entry['sha']==expectedrow and made,'prefill')
                heads=[x['first_logits'] for x in data if x['event']=='batch' and x['arm']==arm]
                require(len(heads)>0 and heads==orig,'batches')
            counts=get('closed',arm)
            decode=[x for x in data if x.get('arm')==arm and x['event']=='decode']
            require(len(decode)==int(made),'dependent run')
            k=counts['restricted']
            overlap=counts['kept' if arm==active else 'agreement']
            require(k==counts['rows' if phase=='whole' else 'decode_rows'] and
                    0<=overlap<=k*8 and counts['calls']%48==0 and
                    counts['decode_rows']==(48*(decode[0]['tokens']-16) if made else 0),'calls')
            if made:chosen.append((arm,g))
            print(f"| {p} | {c} | {entry['kept']} | {100*overlap/(k*8):.3f} | {'yes' if made else 'no'} |")
    print('\n| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    wins=[]
    for arm,g in chosen:
        r=score('resident01' if arm==active else label,get,arm,g)
        if r['totals']['pass_native']==16:wins.append(arm)
    print(f"\nThe prior {active} observation is reused. Other names start with the bank, then the program.")
    print(f"\nEligible at 16/16 and 15/15: {', '.join(wins)}. Additional CPU run {finish['seconds']:.2f} s.")


if __name__=='__main__':
    report(sys.argv[1])
