"""Reconcile the independent full comparison with the per-contrast audit."""
from pathlib import Path
import json

BASE=Path('../inkling_warp_v11')
def load(path):
    return json.loads((BASE/path).read_bytes())


def changes():
    panels=load('head_to_head/primary/recount.json')
    audit=load('phase_margin/receipt.json')
    tasks={'solo-S2':'Two', 'binding-S2':'Two, bound', 'solo-S4':'Parity',
           'binding-S4':'Parity, bound','binding-S1':'Disagreement, bound'}
    assert panels['development_only'] and not panels['blind_open']
    assert set(panels['groups'])==set(audit)==set(tasks)
    rows=[]
    diff=[]
    individual=[]
    margins=[]
    for g,label in tasks.items():
        v=panels['groups'][g]
        a=audit[g]
        s=v['scores']
        counts=lambda k:(s[k]['correct'],s[k]['complete_pairs'])
        fmt=lambda t:'/'.join(map(str,t))
        assert v['winning_choices']==[]
        for k in ('walsh512','coupling','integer'):
            c=v['comparisons'][k]
            if c['applicable']['beats_fitted_set']:individual.append((g,k))
            assert not c['fit'] and not c['all']['leads']
        for k in a['raw']:
            if k=='restored':continue
            b=a['raw'][k]
            assert counts(k)==(b['items'],b['pairs']) and s[k]['ordered']==b['ordered']
        assert v['fit']['lora']['correct']==48 and v['fit']['lora']['ordered']==24
        assert s['activation']['right']==s['integer']['right']
        assert not v['retention']['integer']['lost'] and not v['retention']['integer']['lost_grid']
        f=BASE/'query'/'runs'/g
        assert (f/'lora.bin').stat().st_size==86016 and (f/'integer.bin').stat().st_size==448
        rows.append(' & '.join([label]+[fmt(counts(k)) for k in
                 ('qbase','walsh512','coupling','integer','lora','lora_offset')])+r' \\')
        m=a['compared']['qbase']
        r=a['oracle']
        ratio=a['effects']['integer']['fraction']
        diff.append(' & '.join([label,str(s['qbase']['ordered']),str(s['integer']['ordered']),
                    f"{len(m['gained'])}/{len(m['reversed'])}",f"{r['max_items']}/{r['max_pairs']}",
                    str(r['fewest_disagreements']),f"{100*ratio:.2f}"])+r' \\')
        margins.append(v['fit']['integer']['bce'])
    assert individual==[('binding-S4','integer')]
    assert [g for g in tasks if audit[g]['passes']]==['solo-S4']
    v=audit['solo-S4']
    assert v['compared']['qbase']['gained']==[6,10,11]
    assert v['oracle']['frontier']==[[18,5]]
    b=audit['binding-S4']
    assert b['oracle']['fewest_disagreements']==0
    assert b['oracle']['frontier']==[[21,6]]
    assert (b['mean']['val']['items'],b['mean']['val']['pairs'])==(20,5)
    assert b['fitted']['qbase']['scalar']['val']['items']==13
    return dict(changeRows='\n'.join(rows),changeOrders='\n'.join(diff),
             changeLossLo=f"{min(margins):.3f}",changeLossHi=f"{max(margins):.3f}",
             changeMax=f"{v['raw']['integer']['items']}",changePaired=f"{b['raw']['integer']['items']}",
             changePeer=str(b['raw']['lora']['items']))
