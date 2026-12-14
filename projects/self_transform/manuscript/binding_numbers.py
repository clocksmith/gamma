"""Which changes were common to both people in a report?"""
import json, statistics
from pathlib import Path
from fractions import Fraction

def binding_values():
    top=Path('../inkling_warp_v11')
    root=top/'split17/records'
    def read(name):
        return [json.loads(x) for x in (root/name).read_text().splitlines()]
    rec=json.loads((root/'verdict.json').read_text())
    gold=json.loads((top/'duel/manifest.json').read_text())
    rows=[r for r in gold if r['group']=='binding-S2' and r['split']=='val']
    assert len(rows)==32
    pairs=[]
    for j in range(16):
        p,n=[next(r['id'] for r in rows if (r['pair'],r['gold'])==(j,lab)) for lab in ('YES','NO')]
        pairs.append((p,n))
    d={}
    for r in read('eval.jsonl'):
        key=r['arm'],r['id']
        assert key not in d
        d[key]=Fraction(r['margin'])
    def hit(a,i):
        return d[a,i]>0
    tab=[]
    for key,name in [('base','Unedited'),('svd_lora','Output only'),('query','Query only'),
                     ('joint','Query and output'),('role_ridge','Roles in text, ridge')]:
        x=(rec['validation']|rec['external'])[key]
        hits=x['correct'],x['ordered'],x['complete_pairs']
        if key in rec['validation']:
            assert hits==(sum(hit(key,p)+(not hit(key,n)) for p,n in pairs),
                          sum(d[key,p]>d[key,n] for p,n in pairs),
                          sum(hit(key,p) and not hit(key,n) for p,n in pairs))
        tab.append(name+' & '+' & '.join(map(str,hits))+r'\\')
    delta=lambda i:d['joint',i]-d['base',i]
    same=sum((delta(p)+delta(n))**2 for p,n in pairs)
    unlike=sum((delta(p)-delta(n))**2 for p,n in pairs)
    assert same+unlike==2*sum(delta(r['id'])**2 for r in rows)
    z=rec['validation']['joint']
    old=read('local.jsonl')
    tv=[]
    changed=[]
    for visit in range(1,4):
        q=[r['arms']['query_init'] for r in old if r['use']==visit]
        assert sum(r['heads'] for r in q)==1152
        assert sum(r['entered'] for r in q)==sum(r['exited'] for r in q)==0
        assert sum(r['before'] for r in q)==480
        tv.append(statistics.median(t for r in q for t in r['tv']))
        changed.append(100*sum(r['winner_changes'] for r in q)/1152)
    assert not rec['strong_clamp'] and not rec['fit_pass']
    return dict(bindRows='\n'.join(tab),bindCommon=f'{100*float(same/(same+unlike)):.1f}',
                bindUp=len(z['corrected_ids']),bindDown=len(z['broken_ids']),
                bindFit=rec['training']['ordered'],bindLow=f'{min(changed):.1f}',
                bindHigh=f'{max(changed):.1f}',bindVariation=', '.join(f'{v:.2f}' for v in tv))
