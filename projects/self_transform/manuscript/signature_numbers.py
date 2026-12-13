"""Attach the signature argument to the exact development witnesses."""
from pathlib import Path
import json

def signature_values():
    base=Path('../inkling_warp_v11')
    data=json.loads((base/'ceilings/bounds.json').read_text())
    verdict=json.loads((base/'facts/verdict.json').read_text())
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
    return dict(**values,signatureMax=sum(v['facts']['complete'] for v in data.values()),signatureRows='\n'.join(rows),signatureAmendLoops=data['S4']['facts']['identical'])
