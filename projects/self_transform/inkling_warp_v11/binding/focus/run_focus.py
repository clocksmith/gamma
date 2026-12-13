"""One extra binary prediction per text. No access to paired examples at decision time."""
import json,time
from pathlib import Path
from role import canon
from screen import initialize,set_precision,encode,rules,Paths,emit,t

def flush(f,m,task,chunk):
    seqs=[r[1] for r in chunk]
    start=time.monotonic_ns()
    p=Paths(seqs)
    b=time.monotonic_ns()
    y=p.margins(m,[])
    c=time.monotonic_ns()
    assert y.shape==(len(chunk),) and t.isfinite(y).all()
    for (uid,*_),v in zip(chunk,y,strict=True):
        print(json.dumps(dict(id=uid,arm='focused',margin=float(v)),allow_nan=False),file=f,flush=True)
    emit('focused',task=task,ids=[r[0] for r in chunk],normalize=sum(r[2] for r in chunk),
         encode=sum(r[3] for r in chunk),prepare=b-start,forward=c-b,tokens=p.total,nodes=len(p.ids))

def main():
    m=initialize()
    set_precision(m,'fp16')
    set_precision(m,'q16')
    rows=list(map(json.loads,Path('focus/input.jsonl').read_text().splitlines()))
    with Path('focus/margins.jsonl').open('x') as f:
        for task in rules:
            nodes=set()
            chunk=[]
            for row in rows:
                assert set(row)=={'id','task','text'}
                if row['task']!=task:continue
                a=time.monotonic_ns()
                text=canon(row['text'])+' Decide for TARGET.'
                b=time.monotonic_ns()
                seq=encode(rules[task],text)
                c=time.monotonic_ns()
                extra={tuple(seq[:i]) for i in range(1,len(seq)+1)}
                if len(nodes|extra)>820:
                    flush(f,m,task,chunk)
                    nodes=set()
                    chunk=[]
                nodes|=extra
                chunk.append((row['id'],seq,b-a,c-b))
            flush(f,m,task,chunk)

if __name__=='__main__':main()
