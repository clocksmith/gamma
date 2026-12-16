"""Verify the private bundle's dimensions and compare four matched prompt conditions."""
from desks import DESKS
from calls_report import INPUTS
from choice_report import SCHEMA
from trials_report import grades,solved
from desk_report import cost,verified
from recount import require,base,logits
from delimit_report import panel
from desk_pairs import outcomes
import sys

PIN='e329e51ade8370829172802e4b2ae70dc7a3795eaf34f44b665a25737a2acfd0'


def analyze(label):
    prev,p=grades('usual01')
    calls={k:p[k] for k in ('catalog','shared','near')}
    sides=('earlier','turn')
    arms=[d+'_'+sides[(i+j)%2] for i,d in enumerate(DESKS) for j in range(2)]
    logs,items=verified(label,arms)
    events=lambda k:[x for x in logs if x['event']==k]
    study,=events('bundle')
    require((study['seed'],study['size'],study['book'],study['delta'])==(151935,15934,5552,10018) and
            study['size']==12+study['book']+study['delta']+288+64 and study['input']==INPUTS and
            study['archive']==PIN and study['edit']==next(x['packet'] for x in prev if x['event']=='attached'
                                                      and x['arm'].endswith('_shared')),'packet')
    require(logs[-1]['seconds']<9600,'time')
    def from_trial(d,mode,stage):
        v,=[r for r in prev if r['event']==stage and r['arm']==d+'_'+mode]
        return v
    for stage in ['attached','active','decode','restored','closed']:
        require([q['arm']for q in events(stage)]==arms,'order')
    for i,a in enumerate(arms):
        d,m=a.split('_')
        left=events('attached')[i]
        right=events('closed')[i]
        held=events('active')[i]
        post=events('restored')[i]
        require(held['sha']==from_trial(d,'shared','active')['sha'] and held['kept']==15-len(held['lost']),'facts')
        require(post['sha']==logits and post['model']==(base if i%2 else None),'undo')
        require(left['schema']==SCHEMA and left['bytes']==48416,'schema')
        require(events('decode')[i]['inputs']==from_trial(d,'near','decode')['inputs'],'prompts')
        require(right['earlier']>0 and right['current']>0 and right['forwards']>1 and
                right['current']+right['earlier']==sum(q['nodes']for q in events('batch')if q['arm']==a),'cost')
        scope=calls.setdefault(m,dict(items=[],facts=[]))
        scope['items'].extend(items[a])
        scope['facts'].append(held['kept'])
    expected={q['case'] for q in calls['near']['items']}
    for m,v in calls.items():
        require(len(v['items'])==len(expected)==128 and {q['case']for q in v['items']}==expected and
                all(q['valid']and q['ended']and q['fields']==(q['values']and q['roles']) for q in v['items']),'calls')
    return prev,logs,calls


def table(label):
    prev,logs,calls=analyze(label)
    print('# Can one 15,934-byte program combine attention and retrieval?\n')
    print('| Policy | Action | Count | Names | Values | Fields | Complete | Kept /15 |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    hits={}
    for m,v in calls.items():
        counts=[sum(q[k] for q in v['items']) for k in ('action','arity','roles','values','fields','exact')]
        hits[m]=solved(v)
        print('|',m,'|',' | '.join(map(str,counts+[min(v['facts'])])),'|')
    d,ordinary=panel()
    _,p=grades('usual01')
    for k,item in p.items():
        ordinary['mask-'+k]=tuple({r['case']for r in item['items']if r[f]}for f in ('action','fields'))
    best=outcomes(d,ordinary)
    hits['pair']=ordinary[best['action']][0]&ordinary[best['fields']][1]
    print(f"\nReference pair of {best['action']} actions and {best['fields']} fields, {len(hits['pair'])} calls.")
    print('\n| Policy | Compared to | Fixed | Broke | Net | New to both near and shared |')
    print('|---|---|---:|---:|---:|---:|')
    count=lambda m:len(hits[m])
    for m,x in [('shared','catalog'),('near','catalog'),('earlier','near'),('turn','near'),
                ('turn','earlier'),('earlier','pair'),('turn','pair')]:
        print('|',m,'|',x,'|',len(hits[m]-hits[x]),'|',len(hits[x]-hits[m]),'|',count(m)-count(x),'|',
              len(hits[m]-hits['shared']-hits['near']),'|')
    print('\nChange in the effect of adding the same edit when examples are present, in calls')
    for m in ('earlier','turn'):
        print(f"\n* {m} had {count(m)-count('near')-count('shared')+count('catalog'):+d}.")
    cost(prev,['catalog','near','shared'])
    cost(logs,['earlier','turn'])
    print(f"\nAll combined runs {logs[-1]['seconds']:.2f} s, peak {logs[-1]['peak_kib']:,} KiB.")
    for field in ('expand','retrieve','undo_s','verify_s'):
        x=sum(q.get(field,0)for q in logs)
        print(f"\n* {field} {x:.5f} s over both policies and all six desks.")


if __name__=='__main__':
    table(sys.argv[1])
