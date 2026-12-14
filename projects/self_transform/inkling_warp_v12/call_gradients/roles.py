"""Map fitting token IDs to nonoverlapping character roles. Export no data or task texts."""
from __future__ import annotations
from collections import Counter
import json,sys,hashlib
from pathlib import Path

ROLES=('action','field','value','delimiter','mixed','stop')
SYN={'delimiter','stop'}
TERM='<|end_message|>'
PARENT=Path(__file__).resolve().parent


def need(ok,s):
    if not ok:raise ValueError(s)


def digest(val):
    return hashlib.sha256(json.dumps(val,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def read(path):return json.loads(Path(path).read_bytes())


def labels(row,tok):
    sequence=[('action',row['action'])]
    for k,v in row['args']:
        sequence.extend((('delimiter','|'),('field',k),('delimiter','='),('value',v)))
    text=''.join(s for _,s in sequence)
    need(text==row['target'],'field transcription')
    encoded=tok.encode(text+TERM)
    need(encoded.ids==row['goal'] and encoded.ids[-1]==200010 and 200010 not in encoded.ids[:-1],'tokens')
    spans=[kind for kind,fragment in sequence for _ in fragment]
    roles=[]
    cursor=0
    for lo,hi in encoded.offsets[:-1]:
        need(lo==cursor and lo<hi<=len(text),'character coverage')
        cursor=hi
        keys=set(spans[lo:hi])
        roles.append(keys.pop() if len(keys)==1 else 'mixed')
    need(cursor==len(text) and len(roles)+1==len(row['goal']),'ending')
    roles.append('stop')
    return roles


def split(source,tok):
    rows=read(source)['fit']
    table={r['case']:labels(r,tok) for r in rows}
    count=Counter(k for v in table.values() for k in v)
    need(len(table)==len(rows)==256 and sum(count.values())==3611 and count['stop']==256,'positions')
    report=dict(cases=len(rows),positions=sum(count.values()),roles={k:count[k] for k in ROLES},
                syntax=sum(count[k] for k in SYN),digest=digest(table),fit=digest(rows))
    return rows,table,report


if __name__=='__main__':
    from tokenizers import Tokenizer
    rows,table,report=split(sys.argv[1],Tokenizer.from_file(sys.argv[2]))
    print(json.dumps(report,sort_keys=True,indent=1))
