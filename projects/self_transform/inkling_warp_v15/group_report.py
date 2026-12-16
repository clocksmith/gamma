"""Match captures and replay the promotion rule without running the model."""
import json
import math
import sys
from hashlib import sha256

from recount import RAW,base,logits,digest
from choice_report import fitted


def groups(label):
    assert __debug__
    ref,_,selected,_=fitted('choice01')
    records=[json.loads(x) for x in (RAW/(label+'.jsonl')).read_bytes().splitlines()]
    def get(event):return [q for q in records if q['event']==event]
    def one(k):
        entry,=get(k)
        return entry
    assert one('runtime')['threads']==6 and one('runtime')['device']=='cpu'
    assert (one('open')['model'],one('open')['logits'])==(base,logits)
    assert [(r['arm'],r['model'],r['sha']) for r in get('restored')]==[
        (k,base,logits) for k in ('capture','final')]
    assert one('complete')==records[-1] and one('complete')['seconds']<4800
    assert max(r.get('peak_kib',0) for r in records)<52*2**20
    for x,y in zip(ref,get('features'),strict=True):
        assert all(x[k]==y[k] for k in 'split index desk positions decisions copy features target bytes'.split())
    g=one('groups')
    assert g['seed']==152009 and g['tests'][0]==8736 and 0<=g['tests'][1]<1.e-12
    assert g['initial']==digest(RAW.parent/'terminal.selection')
    start={r['arm']:r for r in selected}
    assert g['modes']==[x['mode'] for x in get('proposed')]==['plain','focused']
    assert [(x['mode'],x['rule']) for x in get('adjusted')]==[
        (m,k) for m in g['modes'] for k in ['token','whole','stair']]
    for q in get('proposed')+get('adjusted'):
        m=q['mode']
        if q['event']=='proposed':
            assert q['packet']==start[m]['packet']
            assert q['val']['hits']==start[m]['hits'] and abs(q['val']['loss']-start[m]['loss'])<.0001
        else:
            b=(RAW/(label+'_'+m+'_'+q['rule']+'.bin')).read_bytes()
            assert sha256(b).hexdigest()==q['packet'] and sha256(b[:-32]).digest()==b[-32:]
            old=(RAW/('choice01_'+m+'.bin')).read_bytes()
            assert len(old)==len(b) and old[:951]==b[:951] and q['steps']==64
        for field,n,dec in [('train',192,1277),('val',64,422)]:
            v=q[field]
            assert (v['n'],v['decisions'])==(n,dec)
            assert 0<=v['hits']<=dec and 0<=v['greedy']<=n
            assert 0<=v['exact_mass']<=n and math.isfinite(v['loss'])
            assert 0<=v['mixed']<=v['partial']+1.e-10 and v['partial']<=1
    return g, get('proposed'), get('adjusted'),one('complete')


def analyze(label):
    g,b,a,c=groups(label)
    candidates=[]
    print('# One additional pass over the 192 training calls\n')
    print('| Program | Update | Train /192 | Validation /64 | Sum exact probabilities /64 | Varied whole groups | Varied partial groups |')
    print('|---|---|---:|---:|---:|---:|---:|')
    for parent in b:
        items=[parent]+[q for q in a if q['mode']==parent['mode']]
        target=max(q['val']['greedy'] for q in items[:2])
        for r in items:
            v=r['val']
            method=r.get('rule','initial')
            print(f"| {r['mode']} | {method} | {r['train']['greedy']} | {v['greedy']} |"
                  f" {v['exact_mass']:.3f} | {v['mixed']:.2%} | {v['partial']:.2%} |")
            if method in ('whole','stair') and v['greedy']>=40 and v['greedy']-target>=5:
                candidates.append((v['greedy']-target,r['mode'],method))
    print('\nGreedy counts require every decision on the correct history. Probability sums and group rates use temperature one.')
    print(f"Original hashes matched for every feature and target batch. Enumeration error {g['tests'][1]:.3g}.")
    print(f"Worker time {c['seconds']:.2f} s, peak {c['peak_kib']:,} KiB.")
    if candidates:
        _,mode,rule=max(candidates,key=lambda a:a[0])
        print(f'Advance {mode} with {rule} and its token control to free generation.')
    else:print('Stop. Neither group objective passed the validation rule.')


if __name__=='__main__':
    analyze(sys.argv[1])
