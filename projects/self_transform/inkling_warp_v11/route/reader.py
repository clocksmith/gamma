"""Portable interactive view of the two locked experiments. No external data or scripts."""
import json,re
from pathlib import Path
import tables
from joint_score import evaluate
from route_score import read_predictions

def report():
    panel=tables.read('../bithead/panel.json')
    original=list(read_predictions(Path('../bithead/runs/predictions.jsonl')))
    more=list(read_predictions(Path('runs/predictions.jsonl')))
    verdict=evaluate(panel,tables.read('../bithead/roster.json'),iter(original),iter(more))
    assert verdict==tables.read('verdict.json')
    totals=tables.combined()
    pred={}
    for r in original+more:
        k=r['arm']
        assert r['indices']==[v[0] for v in panel['assess']]
        pred[k]=r['predicted']
        assert totals[k]['correct']==sum(b==x for (_,b,_),x in zip(panel['assess'],pred[k],strict=True))
    entries={k:{a:v[a] for a in ('training','selection','byte_count','extra','prep_s','read_ns','changed','correct')}
             for k,v in totals.items()}
    assert len(entries)==27 and all(re.fullmatch(r'[A-Za-z0-9_]+',k) for k in entries)
    return dict(classes=panel['intents'],requests=[v[:2] for v in panel['assess']],pred=pred,
                summary=entries,comparison=verdict['comparisons'],gates=verdict['quality_gate'],
                controls=verdict['controls'])

def build(data):
    fmt=json.dumps(data,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    return Path('reader.template').read_text().replace('@@REPORT@@',fmt).strip()
if __name__=='__main__':print(build(report()))
