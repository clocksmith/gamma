"""Independent admission, grades, numerical work, and restoration checks."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import math,json,hashlib,sys
from semantics import GRID,result,target

NAMES=('hemlang','aag1091')


def check(x):
    if not x:raise ValueError('inconsistent receipt')


def read(path):
    return json.loads(Path(path).read_bytes())


def tests(probes,r):
    check(len(r['rows'])==len(probes)==16)
    hits=[]
    for p,z in zip(probes,r['rows'],strict=True):
        check(z['kind']=='retain' and z['name']==p['id'] and len(z['scores'])==1)
        y,n,_=z['scores'][0]
        check(y!=n and all(math.isfinite(u) for u in (y,n)))
        hits.append(('YES' if y>n else 'NO')==p['gold'])
    return hits


def functions(tree,k):
    return sum(result(tree,{'a':a,'b':b})==target(k,a,b) for a,b in GRID)


def complete(folder,root):
    load=lambda n:read(folder/(n+'.json'))
    shapes=read(root/'cases_lang.json')
    inv=read(root/'inventory.json')
    probes=read(root/'retain.json')
    ref=load('exit')
    base=load('base-retain')
    hit=tests(probes,base)
    check(ref['original']==base['info']['sha'] and ref['threads']==6 and ref['anchor']['count']==822)
    review={}
    for label in ('base',*NAMES):
        q=load(label+'-cache')
        check(q['arm']==label and len(q['checks'])==4)
        err=[]
        for k,row in enumerate(q['checks']):
            check(row['step']==k and row['full']==row['fast'] and len(row['full'])==len(row['error'])==4)
            err+=row['error']
        check(all(0<=e<=.25 for e in err))
        u=load(label+'-detached')
        check(u['before']==ref['anchor'] and u['replay']==ref['original'] and
              all(u['before'][k]==u['after'][k] for k in ('whole','attention','count')))
        check(load('after-'+label+'-retain')['info']['sha']==ref['original'])
        info=load(label+'-retain')
        check(info['info']['calls']==288 and info['info']['active']==(0 if label=='base' else 288))
        outcomes=tests(probes,info)
        review[label]=dict(retained=sum(outcomes),lost=[p['id'] for p,a,b in zip(probes,hit,outcomes)
                              if a and not b],cache_max=max(err))
        if label=='base':continue
        f=load(label+'-loaded')
        v=load(label+'-numeric')
        check(all(f[k]==x for k,x in inv[label].items()))
        check(f['shape_bytes']==f['payload_bytes'] and f['storage_count']==434 and f['head_rows']==201024
              and f['usable_rows']==200058 and f['ignored_logits']==966)
        check(len(v['checks'])==46 and v['maximum']==max(x['relative'] for x in v['checks'].values())<1e-4)
        review[label].update(live=f['payload_bytes'],check=v['maximum'],load_s=f['load_s'],check_s=v['seconds'])
    result_={'conditions':review,'session':ref}
    for task in NAMES:
        targets={k:v for k,v in shapes.items() if v['group']==task}
        check(len(targets)==(16 if task==NAMES[0] else 15))
        summaries={}
        for label in ('base',task):
            totals=Counter()
            fields=Counter()
            required=Counter()
            winners=[]
            normalized=[]
            ids=set()
            peak=0
            if task==NAMES[0]:
                equivalent=load(label+'-translated')
                check(set(equivalent)==set(targets))
            for part in (0,8):
                stem=f'{label}-{task}-{part}'
                meta=load(stem)
                rows=load(stem+'-outcome')
                check((label,task,part)==(meta['arm'],meta['group'],meta['part']))
                check(set(rows)==set(meta['items']) and not set(rows)&ids)
                ids.update(rows)
                k=meta['work']
                calls=k['forwards']
                check(k['calls']==288*calls and k['active']==(0 if label=='base' else k['calls']))
                check(k['nodes']==meta['n']+meta['emitted']-len(rows))
                check(meta['n']==sum(targets[i]['length'] for i in rows))
                check(meta['emitted']==sum(t['count'] for t in meta['items'].values()))
                check(calls==len(rows)+max(t['count'] for t in meta['items'].values())-1)
                if label!='base':
                    check(k['selected_experts']==384*k['nodes'] and k['mlp_calls']==144*calls)
                totals.update({k:meta[k] for k in ('n','prefill_s','decode_s','emitted')})
                totals.update(k)
                peak=max(peak,meta['cache'])
                for key,row in rows.items():
                    info=meta['items'][key]
                    check(info['pin']==targets[key]['sha'] and info['prefix']==targets[key]['length'] and
                          info['ended']==row['ended'] and 0<info['count']<=targets[key]['cap'])
                    if not row['ended']:check(info['count']==targets[key]['cap'])
                    totals['terminated']+=row['ended']
                    totals['parsed']+=row['raw']['grammar']
                    if not row['fence']:check(row['raw']==row['adjusted'])
                    if task=='hemlang':
                        for view in ('raw','adjusted'):
                            z=row[view]
                            h=functions(z['tree'],key) if z['grammar'] else 0
                            check(z['grid']==h and z['exact']==(h==324))
                        t=equivalent[key]
                        check(t['pass_semantic']==bool(t.get('tree') and row['ended'] and
                                                        functions(t['tree'],key)==324))
                        totals['translatable']+=t['pass_semantic']
                        totals['source_'+t['source']]+=1
                    else:
                        f=row['raw']['fields']
                        check({'target','op','path'}<=set(f) and set(f)<={'target','op','path','old','new'})
                        check(not row['raw']['exact'] or row['raw']['grammar'] and all(f.values()) and row['raw']['body'])
                        fields.update({k:row['ended'] and bool(v) for k,v in f.items()})
                        required.update(f.keys())
                    check(row['pass_raw']==bool(row['ended'] and row['raw']['exact']))
                    check(row['pass_normalized']==bool(row['ended'] and row['adjusted'].get('body',row['adjusted']['exact'])))
                    if row['pass_raw']:winners.append(key)
                    if row['pass_normalized']:normalized.append(key)
            check(ids==set(targets))
            summaries[label]=dict(stats=totals,fields=fields,counts=required,exact=len(winners),
                                  raw=sorted(winners),normalized=sorted(normalized),peak_cache=peak)
        n=len(targets)
        a,b=summaries['base']['exact'],summaries[task]['exact']
        gates=dict(headroom=10*a<3*n,half=b*2>=n,gain=b>=a+4,retention=len(review[task]['lost'])<=1)
        result_[task]=dict(summary=summaries,n=n,admit=all(gates.values()),checks=gates,
                           added=sorted(set(summaries[task]['raw'])-set(summaries['base']['raw'])),
                           lost=sorted(set(summaries['base']['raw'])-set(summaries[task]['raw'])))
    return result_


if __name__=='__main__':
    print(json.dumps(complete(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2,allow_nan=False))
