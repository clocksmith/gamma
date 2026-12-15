"""Read only locked score fields and training-span hashes. No predictor invocation."""
from collections import Counter,defaultdict
from pathlib import Path
from itertools import combinations
import json
from training import digest

HERE=Path(__file__).resolve().parent
SRC=HERE/'../slot_calls'
OUTSIDE='features-features-one'
ARMS=('base','examples','r1','r2','r4','r8','r16','r32',OUTSIDE)
LABELS=('action','fields','values')
ERRORS=['limit','invalid']+['+'.join(q) for n in (1,2,3) for q in combinations(LABELS,n)]


def need(x,m):
    if not x:raise ValueError(m)


def load(k):return json.loads(Path(k).read_bytes())


def pattern(v):
    if not v['ended']:return 'limit'
    if not v['valid']:return 'invalid'
    expect,seen=v['expected'],v['observed']
    need(expect and seen,'empty parsed call')
    bad=[not v['action'],[k for k,_ in expect]!=[k for k,_ in seen],
         [k for _,k in expect]!=[k for _,k in seen]]
    return '+'.join(k for k,b in zip(LABELS,bad) if b) or 'ok'


def rows(records,training,index):
    out={}
    domain=set()
    for case,meta in index.items():
        ref=records[OUTSIDE][case]
        fields=ref['expected']
        known=all(v in training for _,v in fields)
        need(ref['valid'] and [name for name,_ in fields]==meta['slots'],'external')
        errors={}
        for tag,items in records.items():
            q=items[case]
            need(q['expected']==fields and q['valid']==(q['ended'] and bool(q['observed'])),'parse')
            need(q['action']==(q['ended'] and q['title']==digest(meta['action'])),'action')
            need(q['arguments']==(q['valid'] and fields==q['observed']),'args')
            y=pattern(q)
            need(q['exact']==(y=='ok'),'exact')
            errors[tag]=y
        out[case]=dict(action=meta['action'],scenario=meta['scenario'],novel=not known,
                    arity=len(fields),code=errors)
        domain.add(meta['scenario'])
    return out


def tallies(which,results,records):
    n=len(which)
    out={}
    for tag,items in records.items():
        errors=Counter(results[k]['code'][tag] for k in which)
        out[tag]=dict(n=n,exact=errors['ok'],errors=[errors[z] for z in ERRORS],
             common_action=sum(records[OUTSIDE][k]['action'] and items[k]['arguments'] for k in which),
             common_fields=sum(records[OUTSIDE][k]['arguments'] and items[k]['action'] for k in which))
        need(out[tag]['exact']+sum(out[tag]['errors'])==n,'coverage')
    return out


def changes(keys,labels):
    adds,losses=Counter(),Counter()
    both=none=0
    for key in keys:
        x,y=(labels[key]['code'][k] for k in ('r4','r32'))
        if x==y=='ok':both+=1
        elif y=='ok':adds[x]+=1
        elif x=='ok':losses[y]+=1
        else:none+=1
    net=adds.total()-losses.total()
    need(none+both+adds.total()+losses.total()==len(keys),'paired counts')
    return dict(n=len(keys),net=net,win=adds.total(),loss=losses.total(),both=both,neither=none,
                gained={k:adds[k] for k in ERRORS},lost={k:losses[k] for k in ERRORS})


def summary(allrows,records):
    parts={'all':list(allrows)}
    for field in ['novel','arity']:
        for on in (False,True):
            name=('new' if on else 'seen') if field=='novel' else ('many' if on else 'one')
            parts[name]=[k for k,v in allrows.items() if (v['novel'] if field=='novel' else v['arity']>1)==on]
    tall={k:tallies(g,allrows,records) for k,g in parts.items()}
    paired={k:changes(g,allrows) for k,g in parts.items()}
    out=dict(errors=ERRORS,strata=tall,paired=paired)
    for k in ('scenario','action'):
        buckets=defaultdict(list)
        for key,z in allrows.items():buckets[z[k]].append(key)
        by={name:changes(ids,allrows) for name,ids in sorted(buckets.items())}
        need(sum(t['net'] for t in by.values())==paired['all']['net'],'conservation')
        out[k]={j:{x:q[x] for x in ('n','net','win','loss','both','neither')} for j,q in by.items()}
    out['drop_scenario']={k:paired['all']['net']-r['net'] for k,r in out['scenario'].items()}
    return out


def run():
    ix=load(SRC/'slot-layout.json')
    training=load(HERE/'values.json')
    values=training['hashes']
    need(training['cases']==256 and training['inputs']==ix['inputs'] and values==sorted(set(values)),'fitting')
    review=load(SRC/'audit.json')
    need(review['external']==OUTSIDE and review['fresh_hash']==ix['fresh']['digest'],'comparison')
    index={r['case']:r for r in ix['cases']['dev']}
    records={k:load(SRC/('outside' if k==OUTSIDE else 'slot-ranks')/(k+'-score.json'))['results'] for k in ARMS}
    need(all(set(r)==set(index) for r in records.values()),'case alignment')
    r=rows(records,set(values),index)
    y=summary(r,records)
    q=y['paired']['all']
    need(q['net']==review['decision']['net'] and q['n']==128,'net')
    need(all(q[k]==review['paired']['r4'][k] for k in ('win','loss','both','neither')),'overlap')
    need(y['paired']['new']['n']==ix['dev_unseen_values']==101 and len(y['scenario'])==14 and
         len(y['action'])==32 and all(z['n']==4 for z in y['action'].values()),'subsets')
    for name,arm in review['arms'].items():need(y['strata']['all'][name]['exact']==arm['exact'],'arm')
    control=y['strata']['all'][OUTSIDE]
    need(control['common_fields']==control['common_action']==control['exact']==38,'outside')
    return dict(**y,records=r)


if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
