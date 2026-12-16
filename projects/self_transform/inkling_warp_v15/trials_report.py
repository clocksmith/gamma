"""Check complete annotations, grammar tests and per-setting retention."""
from hashlib import sha256
import json
import sys
from assistant_controls import combined
from calls_report import INPUTS
from choice_report import SCHEMA,ARMS
from desk_report import cost,verified
from desks import DESKS,METHODS
from recount import RAW,logits,base,require

PROTOCOLS={'usual':[*METHODS,'shared'],'terminal':ARMS}


def grades(label):
    style=next(k for k in PROTOCOLS if label.startswith(k))
    modes=PROTOCOLS[style]
    arms=[d+'_'+modes[(i+j)%len(modes)] for i,d in enumerate(DESKS) for j in range(len(modes))]
    logs,grades=verified(label,arms)
    def events(k):return [r for r in logs if r['event']==k]
    def read(label):
        return (RAW.parent/label).read_bytes()
    manifest=read(style+'.selection')
    doc=json.loads(manifest)
    require(set(doc)==set(modes)-set(METHODS),'program list')
    for name,h in doc.items():
        path=('calls01' if style=='usual' else 'choice01')+'_'+name+'.bin'
        require(sha256((RAW/path).read_bytes()).hexdigest()==h,'fitted')
    q,=events('input')
    require(q['input']==INPUTS and q['style']==style and q['policies']==modes and
            q['schema']==SCHEMA and sha256(manifest).hexdigest()==q['manifest'],'source')
    for stage in ('attached','active','decode','restored','closed'):
        require([q['arm'] for q in events(stage)]==arms,'order')
    require(logs[-1]['seconds']<9000,'time')
    results={}
    d,_=combined()
    for i,arm in enumerate(arms):
        desk,mode=arm.split('_')
        a,p,r=[events(k)[i] for k in ('attached','active','restored')]
        require(a['packet']==doc.get(mode) and (a['bytes']>0)==(a['packet'] is not None),'bytes')
        require(r['sha']==logits and r['model']==(base if i%len(modes)==len(modes)-1 else None),'undo')
        if mode in METHODS:require(p['kept']==15 and p['sha']==logits,'unmasked base')
        require(15-len(p['lost'])==p['kept'],'facts')
        values=grades[arm]
        require({v['case'] for v in values}=={z for z in d if d[z]==desk} and
                all(v['valid'] and v['ended'] and v['fields']==(v['roles'] and v['values'])
                    and (v['arity'] or not (v['roles'] or v['values'])) for v in values),'grammar')
        j=results.setdefault(mode,dict(items=[],facts=[],resident=a['bytes']))
        require(j['resident']==a['bytes'],'same program')
        j['items'].extend(values)
        j['facts'].append(p['kept'])
    require(all(len(r['items'])==128 and len(r['facts'])==6 for r in results.values()),'coverage')
    return logs,results


def solved(r):
    return {q['case'] for q in r['items'] if q['exact']}


def table(label):
    logs,result=grades(label)
    d,m=combined()
    ref=m['near'][0]&m['block6-linked'][1]
    print('# Constrained generation on all 128 assistant requests\n')
    print('| Method | Action | Count | Roles | Values | Fields | Complete | Won | Lost | Worst retained /15 | Expanded parameters B |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for mode,r in result.items():
        done=solved(r)
        totals=[sum(q[k] for q in r['items']) for k in ('action','arity','roles','values','fields','exact')]
        print('|',mode,'|',' | '.join(map(str,totals+[len(done-ref),len(ref-done),min(r['facts']),r['resident']])),'|')
    print('\nWins and losses against the 67-call composite. All requests ended in a legal call.')
    print('\n| Method |',' | '.join(DESKS),'|')
    print('|---|'+'---:|'*len(DESKS))
    for mode,r in result.items():
        print('|',mode,'|',' | '.join(str(sum(d[x]==s for x in solved(r))) for s in DESKS),'|')
    if 'plain' in result:
        comparisons=[(u,v,solved(result[v])) for u,v in [('values','plain'),('focused','context'),
                                                         ('context','plain'),('focused','values')]]
    else:
        _,b=verified('calls01',[d+'_shared' for d in DESKS])
        comparisons=[(u,'original '+u,set.intersection(*m[u])) for u in METHODS]
        comparisons.append(('shared','original shared',{q['case'] for x in b.values() for q in x if q['exact']}))
    print('\n| Method | Versus | Gained | Lost | Net |')
    print('|---|---|---:|---:|---:|')
    for u,v,b in comparisons:
        a=solved(result[u])
        print('|',u,'|',v,'|',len(a-b),'|',len(b-a),'|',len(a)-len(b),'|')
    cost(logs,result.keys())
    print(f"\nTrial wall {logs[-1]['seconds']:.2f} s, peak {logs[-1]['peak_kib']:,} KiB.")


if __name__=='__main__':
    table(sys.argv[1])
