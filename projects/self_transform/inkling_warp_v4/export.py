import json
import re
import sys
from pathlib import Path

def export(log):
    out=[]
    for row in log:
        if row['type']!='answer':
            continue
        p={k:row[k] for k in ('id','arm','text')}
        out.append(p)
        if p['arm']=='base':
            raw=p['text']
            runs=re.findall('[0-9]+',raw)
            if p['id'].startswith('range-') and len(runs)>=2:
                raw=json.dumps('bytes='+runs[0]+'-'+runs[1])
            out.append(dict(p,arm='format',text=raw))
    assert len(out)==len({(p['arm'],p['id']) for p in out})==72
    return out

if __name__=='__main__':
    for p in export([json.loads(line) for f in sys.argv[1:] for line in Path(f).read_text().splitlines()]):
        print(json.dumps(p))
