"""Audit factor fits, exact packet replay and performance without the checkpoint."""
from __future__ import annotations
import sys,math,hashlib,statistics
import json
from pathlib import Path

AXES=('sibling','cross','split','adjacent')
NAMES=('shift','turn','wave','both','real','wide')
SITES=(11,17,23)
FAMILIES=('teacher','rank4')


def need(q,z):
    if not q:raise ValueError(z)


def sha(b):return hashlib.sha256(b).hexdigest()


def summarize():
    previous=json.loads(Path('../span/summary.json').read_bytes())
    original={(x['name'],x['layer']):x for x in previous if x['layout']=='sibling'}
    prior=[json.loads(t) for t in Path('../span/span.jsonl').read_text().splitlines()]
    targets={(x['source'],x['key']):x for x in prior if x['layout']=='sibling'}
    rows=[json.loads(s) for s in Path('fit.jsonl').read_text().splitlines()]
    need(len(rows)==56,'fit count')
    baseline={(r['family'],r['site']):r for r in rows if r['kind']=='baseline'}
    refs={}
    for x in rows:
        if x['kind']=='packets':
            need(len(x['sha'])==25 and all(k.startswith(x['family']+'-') for k in x['sha']),'packet family')
            refs.update(x['sha'])
    need(len(refs)==50,'packet count')
    blobs={}
    for k,h in refs.items():
        b=Path('packets',k+'.bin').read_bytes()
        need(len(b)==4092 and sha(b)==h and sha(b[:-32])==b[-32:].hex(),'seal')
        need(b[:4]==(b'Q212' if k.endswith('q2') else b'CE12'),'tag')
        blobs[k]=b
    sections={}
    for x in rows:
        if x['kind']!='fit':continue
        family,site,axis=x['family'],x['site'],x['axis']
        m=x['labels']
        need(x['energy']==targets[family,site]['energy'] and
             set(x['answers'])==set(NAMES[5:] if m==10 else NAMES[:5]),'membership')
        need(len(x['clusters']['history'])==4,'restarts')
        end=[]
        for h in x['clusters']['history']:
            need(len(h)<=25 and min(b-a for a,b in zip(h,h[1:]))>=-1e-10,'alternation')
            end.append(h[-1])
        need(max(end)==x['clusters']['free']==end[x['clusters']['k']],'start selection')
        sh=x['shift']
        need(sh==x['offset_gains'].index(max(x['offset_gains'])),'scale selection')
        scores=x['answers']
        for mode,r in scores.items():
            tag=family+'-'+axis+'-'+mode
            p=16+1348*SITES.index(site)
            d=blobs[tag][p:p+1348]
            need(sha(d)==r['sha'] and list(d[:4])==[site,AXES.index(axis),NAMES.index(mode),sh],'site')
            need(math.isclose(1-r['cost']/x['energy'],r['gain'],abs_tol=1e-12),'energy')
            if mode in ('shift','wide'):
                need(math.isclose(r['gain'],x['offset_gains'][sh]/x['energy'],abs_tol=1.e-9),'mean')
            else:
                other=blobs[family+'-'+axis+'-shift'][p+4:p+4+1152]
                need(d[4:4+1152]==other,'common labels')
                need(r['gain']+1e-10>=scores['shift']['gain'],'shift included')
                if mode=='both':need(r['gain']+1e-10>=max(scores[k]['gain'] for k in NAMES[:3]),'nested')
            sections[tag,site]=r
    need(len(sections)==144,'site count')
    info={}
    for family in FAMILIES:
        prev={}
        for k in SITES:
            o=original[family,k]
            a=baseline[family,k]
            vals=a['values']
            need(len(vals)==33 and max(vals)==vals[a['iteration']] and
                 abs(o['q2']-vals[0])<1.e-10 and a['grid']==targets[family,k]['bytes_sha'],'LoRA target')
            need(max(vals)<=a['rank_one']+1e-9,'unconstrained optimum')
            prev[k]=dict(energy=targets[family,k]['energy'],relaxed=o['full'],upper=o['upper'],q2=o['q2'],
                        refit=max(vals),rank1=o['rank1'])
        total=sum(z['energy'] for z in prev.values())
        agg={key:sum(v['energy']*v[key] for v in prev.values())/total for key in ('relaxed','upper','q2','refit','rank1')}
        arm={}
        for axis in AXES:
            data={mode:[sections[family+'-'+axis+'-'+mode,k] for k in SITES] for mode in NAMES}
            gains={k:1.-sum(r['cost'] for r in v)/total for k,v in data.items()}
            fraction=lambda p,z:(z['gain']-p['upper'])/(p['q2']-p['upper'])
            spans=[fraction(p,v) for p,v in zip(prev.values(),data['both'],strict=True)]
            old=[p['upper'] for p in prev.values()]
            arm[axis]=dict(mean=gains,by_layer={k:[r['gain'] for r in v] for k,v in data.items()},
                           gap_fraction=spans,all_bottlenecks=min(spans)>=.5,
                           extra_pp=100*(gains['both']-gains['shift']),
                           active_both=[sum(v['active'][j] for v in data['both']) for j in range(3)])
        best=max(x['mean']['both'] for x in arm.values())
        comp=max(agg['refit'],max(a['mean'][k] for a in arm.values() for k in ('shift','wide','real')))
        info[family]=dict(by_layer=prev,agg=agg,layouts=arm,best_complex=best,best_other=comp,
                          margin_pp=100*(best-comp),complex_pass=best>=comp+.01)
    r=json.loads(Path('inverse.json').read_bytes())
    root=json.loads(Path('../response/domain.json').read_bytes())['sha']
    need(r['root']==root and r['resident']==84934656 and len(r['events'])==r['count']==124,'loop')
    states={():root}
    seen=set()
    prior=()
    counts={3:0,5:0}
    for e in r['events']:
        t=tuple(e['keys'])
        p=0
        while p<min(len(prior),len(t)) and prior[p]==t[p]:p+=1
        size=len(prior)+len(t)-p*2
        need(e['ops']==size and size>0 and all(q[1]==0 for q in e['counts'].values()),'move')
        if size in counts:counts[size]+=1
        if len(t)==1:
            seen.add(t[0])
            for k in SITES:
                v=sections[t[0],k]
                need(e['hashes'][str(k)]==v['image'],'individual image')
                if not prior:need(e['counts'][str(k)]==[v['skip'],0,v['moved']],'individual counts')
        if t in states:need(states[t]==e['sha'],'matching destination')
        else:
            need(size==len(t) or t[:-1]==prior,'direct reference')
            states[t]=e['sha']
        if size in (3,5):need(t==prior[1:],'out of order')
        prior=t
    need(not prior and len(seen)==48 and counts=={3:4,5:4},'peel')
    return dict(fits=info,images=len(seen),transitions=r['count'],peels=counts,root=root)


def tables(q):
    print('# Relearning which weights share a change')
    print('\nThe first table measures a fraction of the squared change in three complete projections. '
          'All percentages use the same unrounded factor products. Aggregate rows give more weight to sites with larger changes. '
          'The fixed-band entry is a conservative upper bound on one step in the previous representation, with real shifts on every row and band.')
    for key,z in q['fits'].items():
        print('\n## '+('Public Hemlock adapter' if key=='teacher' else 'Three-site rank-four adapter'))
        print('\n| Site | Fixed-band ceiling | Singular two-bit | Refitted two-bit | Full rank one | Learned sibling | Ten-label shift |')
        print('|:--|--:|--:|--:|--:|--:|--:|')
        g=z['layouts']['sibling']
        for key,row in list(z['by_layer'].items())+[('All',z['agg'])]:
            u=[row[a] for a in ('upper','q2','refit','rank1')]
            u+=[g['by_layer'][k][SITES.index(key)] if key in SITES else g['mean'][k] for k in ('both','wide')]
            print('| '+str(key)+' | '+' | '.join(f'{100*v:.4f}' for v in u)+' |')
        print('\n| Pairing | Shift | Turn | Waves | Combined | Three real | Ten-label shift | Combined minus shift (pp) | Closed ≥ half at each site |')
        print('|:--|--:|--:|--:|--:|--:|--:|--:|:--|')
        for axis,entry in z['layouts'].items():
            print('| '+axis+' | '+' | '.join(f"{100*entry['mean'][k]:.6f}" for k in NAMES)+
                  f" | {entry['extra_pp']:.6f} | {'Yes' if entry['all_bottlenecks'] else 'No'} |")
        print(f"\nBest combined minus strongest compact comparison {z['margin_pp']:+.4f} percentage points. "
              f"One-point criterion {'met' if z['complex_pass'] else 'missed'}.")
    print(f"\nAll {q['images']} individually serialized images matched the independent evaluator. "
          f"All {q['transitions']} moves were checked including four five-step and four three-step removals. "
          "These are 48 programs on two different numerical targets, both for the same task.")


if __name__=='__main__':
    out=summarize()
    if sys.argv[1:]==['--table']:tables(out)
    else:print(json.dumps(out,sort_keys=True,indent=1))
