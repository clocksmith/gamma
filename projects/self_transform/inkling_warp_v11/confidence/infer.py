"""Unedited CPU inference. Use the exact original question and causal path."""
from pathlib import Path
import json,time
from run import initialize,t,Paths,emit
from facts.precision import set_precision
from facts.infer import encode,queries

def chunks():
    rows=json.loads(Path('confidence/inputs.json').read_text())
    assert len({r['id'] for r in rows})==len(rows)==192
    assert all(set(r)=={'id','task','text'} for r in rows)
    for task,prompts in queries.items():
        partial=[]
        nodes=set()
        for r in rows:
            if r['task']!=task:continue
            group=[(r['id'],j,encode(r['text'],q)) for j,q in enumerate(prompts)]
            paths={tuple(seq[:i]) for _,_,seq in group for i in range(1,len(seq)+1)}
            if len(nodes|paths)>820:
                yield task,partial,len(nodes)
                nodes=set()
                partial=[]
            nodes|=paths
            partial+=group
        yield task,partial,len(nodes)
def layout():
    return [dict(task=task,n=len(rows),nodes=nodes,tokens=sum(len(s) for _,_,s in rows),
                 longest=max(len(s) for _,_,s in rows)) for task,rows,nodes in chunks()]
def main():
    plan=layout()
    assert plan==json.loads(Path('confidence/layout.json').read_text())
    assert sum(v['n'] for v in plan)==624 and max(v['longest'] for v in plan)<=512
    m=initialize()
    set_precision(m,'fp16')
    set_precision(m,'q16')
    with Path('confidence/fit.jsonl').open('x') as out:
        for k,(task,chunk,n) in enumerate(chunks()):
            t0=time.monotonic()
            p=Paths([s for _,_,s in chunk])
            assert len(p.ids)==n
            margins=p.margins(m,[])
            assert t.isfinite(margins).all()
            for (uid,j,_),v in zip(chunk,margins.tolist(),strict=True):
                print(json.dumps(dict(id=uid,q=j,margin=v),allow_nan=False),file=out,flush=True)
            emit('probed',batch=k,seconds=time.monotonic()-t0,**plan[k])

if __name__=='__main__':main()
