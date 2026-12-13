"""Fixed semantic probes with the unmodified Q16 reference."""
from run import initialize,t,Paths,emit,tokenizer
from facts.precision import set_precision
import json,time
from pathlib import Path
queries={
 'S1':['Did the automatic system indicate a problem rather than a pass?',
       'Did the human observer find something wrong rather than acceptable?'],
 'S2':['Was any person physically hurt?', 'Did a service or activity actually stop, even temporarily?',
       'Was a record lost or destroyed?', 'Was any physical object damaged or broken?'],
 'S3':['Was the credential successfully verified?',
       'Was a temporary hold or suspension imposed on the verified credential, even if later overridden?',
       'Did both distinct custodians sign the release?'],
 'S4':[f'Did the {ordinal} amendment in chronological order take effect? Count all proposals, even rejected ones, when finding its position. Answer NO if that position is absent.' for ordinal in ('first','second','third','fourth')]}
def encode(text,q):
    prompt=("<|message_system|><|content_text|>Read the report. Answer YES only if the report establishes the fact in the question. Otherwise answer NO. Reply YES or NO."
            "<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
            f"<|message_user|><|content_text|>Report: {text}\nQuestion: {q}\nAnswer:<|end_message|><|message_model|><|content_text|>")
    return tokenizer.encode(prompt).ids
def groups(k):
    chunk=[]
    nodes=set()
    items=json.loads(Path('facts/inputs.json').read_text())
    assert len(items)==128 and all(set(r)=={'task','text','id'} for r in items)
    for r in items:
        if r['task']!=k:continue
        seqs=[(r['id'],j,encode(r['text'],q)) for j,q in enumerate(queries[k])]
        new={tuple(s[:i]) for _,_,s in seqs for i in range(1,len(s)+1)}
        if len(nodes|new)>820:
            yield chunk
            nodes=set()
            chunk=[]
        nodes|=new
        chunk+=seqs
    if chunk:yield chunk
def layout():
    return {k:[dict(n=len(chunk),longest=max(len(s) for _,_,s in chunk),tokens=sum(len(s) for _,_,s in chunk),
                    nodes=len(Paths([s for _,_,s in chunk]).ids)) for chunk in groups(k)] for k in queries}
def main():
    assert layout()==json.loads(Path('facts/layout.json').read_text())
    m=initialize()
    set_precision(m,'fp16')
    set_precision(m,'q16')
    with Path('facts/margins.jsonl').open('x') as f:
        for k in queries:
            for i,chunk in enumerate(groups(k)):
                t0=time.monotonic()
                p=Paths([s for _,_,s in chunk])
                ms=p.margins(m,[])
                assert t.isfinite(ms).all()
                for (uid,j,_),v in zip(chunk,ms,strict=True):
                    print(json.dumps(dict(id=uid,q=j,margin=float(v)),allow_nan=False),file=f,flush=True)
                emit('facts',task=k,batch=i,n=len(chunk),tokens=p.total,nodes=len(p.ids),seconds=time.monotonic()-t0)
if __name__=='__main__':main()
