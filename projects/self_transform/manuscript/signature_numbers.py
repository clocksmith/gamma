"""Attach the signature argument to the exact development witnesses."""
from pathlib import Path
import json

def signature_values():
    base=Path('../inkling_warp_v11')
    data=json.loads((base/'ceilings/bounds.json').read_text())
    verdict=json.loads((base/'facts/verdict.json').read_text())
    from collections import Counter
    assert Counter(map(tuple,data['S4']['facts']['edges']))=={
        ('0000','0000'):12,('0001','0000'):1,('1000','0000'):1,
        ('0100','0000'):1,('0000','0100'):1}
    items=json.loads((base/'data.json').read_text())
    records=[json.loads(line) for line in (base/'facts/margins.jsonl').read_text().splitlines()]
    dock={}
    for row in items:
        if row['task']=='S4' and row['split']=='val' and row['pair']==0:
            dock[row['gold']]=row
    dock_values={}
    for y,s in [('NO','was never approved.'),('YES','went into force.')]:
        item=dock[y]
        assert item['text'].endswith(s)
        margins={r['q']:r['margin'] for r in records if r['id']==item['id']}
        assert len(margins)==4 and max(margins.values())<0
        dock_values['dock'+y]=f"{margins[1]:.2f}"
    rows=[]
    values=dict(signatureLoops=0,signatureCycle=0,signatureCut=0,signatureGap=0,
                signatureOrder=0,signatureSoft=0,signatureOracle=0)
    for k,name in zip(['S1','S2','S3','S4'],['Disagreement','Exactly two','Permission','Amendments']):
        hard=data[k]['facts']
        soft=verdict['tasks'][k]['signed_margin']
        assert soft['zero_margins']==0 and soft['complete_pairs']==hard['written']
        r=[hard['identical'],hard['ordered'],hard['complete'],hard['written'],soft['ordered'],soft['increasing_ceiling']]
        for field,v in zip(values,hard['gap']+[r[1],r[4],r[5]],strict=True):values[field]+=v
        rows.append(name+' & '+' & '.join(map(str,r))+r' \\')
    return dict(**values,**dock_values,signatureMax=sum(v['facts']['complete'] for v in data.values()),signatureRows='\n'.join(rows),signatureAmendLoops=data['S4']['facts']['identical'])
