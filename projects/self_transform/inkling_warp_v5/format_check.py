"""Apply LP04's first-two-digit-runs comparator to prior IQ03 outputs."""
import json
import re
from pathlib import Path
from rescore_iq03 import derive,read_rows

root=Path('../inkling_warp_v3')
items=read_rows(root/'prompts.jsonl')
answers=read_rows(root/'result.jsonl')
out={}
for task in ('strict-range-string','tensor-byte-range'):
    key={r['id']:derive(r) for r in items if r.get('task')==task}
    assert len(key)==24
    group=[r for r in answers if r['type']=='answer' and r['id'] in key]
    by_arm={a:{r['id']:r['text'].strip() for r in group if r['arm']==a} for a in ('base','edit')}
    assert len(group)==48 and all(set(k)==set(key) for k in by_arm.values())
    def format_raw(text):
        runs=re.findall('[0-9]+',text)
        return json.dumps('bytes='+runs[0]+'-'+runs[1]) if len(runs)>=2 else text
    by_arm['format']={i:format_raw(s) for i,s in by_arm['base'].items()}
    wins={}
    for a,v in by_arm.items():
        wins[a]={i for i in key if v[i]==key[i]}
    out[task]=dict(correct={a:len(w) for a,w in wins.items()},edit_only=sorted(wins['edit']-wins['format']),
                   format_only=sorted(wins['format']-wins['edit']))
print(json.dumps(out,indent=2))
