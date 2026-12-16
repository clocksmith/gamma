"""Use the exact row prices, saved curves and checksummed programs to verify the static budget."""
from hashlib import sha256
import json
from math import log
import sys

from recount import RAW,base,logits,digest,score,require,read
from resident_plan import ARMS,UNIT,UNITS,build,unpack
from width_plan import BASE


def report(name):
    events=lambda run:list(map(json.loads,(RAW/(run+'.jsonl')).read_text().splitlines()))
    record=events(name)
    reference=events('breadth01')
    def one(event,arm=None):
        r,=[x for x in record if x['event']==event and x.get('arm')==arm]
        return r
    def restored(a):
        q=one('restored',a)
        require(q['sha']==logits and q['model']==base,'undo')
    end=one('complete')
    require(record[-1]==end and end['seconds']<45*60 and end['peak']<52*2**20,'bounds')
    require(one('runtime')['threads']==6 and one('runtime')['manifest']==reference[0]['manifest'],'setup')
    require(one('open')['model']==base and one('open')['logits']==logits,'initial')
    item=one('plan')
    require(item['attention']==BASE==digest(RAW/'breadth01_attention1.bin'),'attention')
    require(item['expert_bytes']==UNIT*UNITS==7835222016,'physical bytes')
    require(item['sha']==next(x['sha'] for x in reference if x['event']=='active'
                              and x['arm']=='attention1'),'anchor')
    def heads(data,arm):
        return [x['first_logits'] for x in data if x['event']=='batch' and x['arm']==arm]
    orig=heads(reference,'attention1')
    require(len(orig)==2,'batches')
    restored('plan')
    arrays=item['rankings']
    captured=[q for q in record if q['event']=='capture']
    require([q['index'] for q in captured]==list(range(4)),'calibration')
    nodes=sum(x['nodes'] for x in captured)
    for i,r in enumerate(arrays):
        n=nodes*(3 if 6<=i<18 else 1)
        require(sum(r['visits']['gain'])==8*n and abs(sum(r['energy']['gain'])-n)<1e-6 and
                abs(sum(r['cover']['gain'])-n*log(9))<1e-6,'incomplete curve')
    print('# Reallocating expert memory across physical layers')
    print(f"\nEach mask plus attention costs 12,784 B. Expert data would occupy {UNIT*UNITS:,} B. "
          f"Calibration {nodes:,} positions through 48 visits, {item['seconds']:.2f} s.")
    print('\n| Method | First six | Recurrent twelve | Last six | Fit selections covered % |')
    print('|---|---|---|---|---:|')
    arms=[]
    for kind in ARMS:
        file=(RAW/f'{name}_{kind}.bin').read_bytes()
        banks=unpack(file)
        require(banks==build(kind,arrays),'allocation')
        chosen=0
        for i,key in enumerate(arrays):
            count=dict(zip(key['visits']['order'],key['visits']['gain'],strict=True))
            chosen+=sum(count[e] for e in banks[i])
        col=[' '.join(str(len(x)) for x in group) for group in (banks[:6],banks[6:18],banks[18:])]
        print('|',kind,'|',' | '.join(col),f'| {chosen*100/(48*8*nodes):.3f} |')
        for phase in ['whole','tail']:
            a=phase+kind
            x=one('active',a)
            r=one('closed',a)
            require(x['packet']==sha256(file).hexdigest() and x['kept']==15-len(x['lost']),'packet')
            restored(a)
            if phase=='tail':
                require(x['sha']==item['sha'] and heads(record,a)==orig,'tail boundary')
            require(r['calls']%48==0 and r['restricted']==r['rows' if phase=='whole' else 'decode_rows']
                    and 0<=r['kept']<=r['restricted']*8,'visits')
            measured=[q for q in record if q.get('arm')==a and q['event']=='decode']
            require(len(measured)==int(x['kept']==15),'retention')
            require(r['decode_rows']==(48*(measured[0]['tokens']-16) if measured else 0),'tail size')
            arms.append((a,x,r,bool(measured)))
    print('\n| Arm | Facts /15 | Positions with restriction | Top-eight overlap % | Wall s |')
    print('|---|---:|---:|---:|---:|')
    for a,x,r,m in arms:
        print(f"| {a} | {x['kept']} | {r['restricted']//48} | "
              f"{100*r['kept']/(8*r['restricted']):.3f} | {r['seconds']:.2f} |")
    print('\nOnly arms passing all protected first-token questions entered generation.')
    print('\n| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    tallies={a:score(name,one,a,read(RAW/'breadth01_attention1.score.json'))['totals']['pass_native']
             for a,x,r,m in arms if m}
    for phase in ['whole','tail']:
        passed=[k for k in ARMS if tallies.get(phase+k)==16]
        print(f"\n{phase.capitalize()} eligible: {', '.join(passed) if passed else 'none'}.")
    print(f"\nCPU total {end['seconds']:.2f} s. Peak {end['peak']:,} KiB. Restricted positions count "
          'inputs to the model, including factual and trie positions in whole. Tail has full prefill. '
          'Only overlap with ordinary choices at the current inputs is counted. No physical timing inference.')


if __name__=='__main__':
    report(sys.argv[1])
