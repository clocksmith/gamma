"""Two-subject enrollment. Neither the model nor this runner gets any blind case."""
import hashlib,json,time
from pathlib import Path
from run import t,Paths,initialize,emit,tokenizer
from make import rules

rows=json.loads(Path('data.json').read_text())
weight='self_attn.o_proj.linear.weight'
def samples(task,split):
    return [r for r in rows if r['task']==task and r['split']==split]

def demos(task,count):
    if count==0:return []
    # Two opposite-label pairs, then two more. Cover all XOR cells and policy levels at four shots.
    idx={'S1':[0,1,2,3],'S2':[0,1,4,6],'S3':[0,1,2,3],'S4':[0,1,2,6]}[task]
    src=samples(task,'fit')
    return [r for i in idx[:count//2] for r in src if r['pair']==i]

def encode(prompt,text,examples=()):
    context=''.join(f"Case: {r['text']}\nAnswer: {r['gold']}\n" for r in examples)
    context+=f"Case: {text}\nAnswer:"
    msg=(f"<|message_system|><|content_text|>{prompt} Reply YES or NO.<|end_message|>"
         "<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
         f"<|message_user|><|content_text|>{context}<|end_message|><|message_model|><|content_text|>")
    return tokenizer.encode(msg).ids

def batches(task,split,shots=0,limit=820):
    subset=samples(task,split)
    examples=demos(task,shots)
    seqs=[encode(rules[task],r['text'],examples) for r in subset]
    assert max(map(len,seqs))<=512
    a=0
    while a<len(seqs):
        end=a; seen=set()
        for b in range(a+2,len(seqs)+1,2):
            nxt={tuple(v[:j]) for v in seqs[b-2:b] for j in range(1,len(v)+1)}
            if len(seen|nxt)>limit:break
            seen|=nxt
            end=b
        assert end>a
        yield subset[a:end],seqs[a:end],len(seen)
        a=end

def digest(*xs):
    h=hashlib.sha256()
    for x in xs:h.update(x.contiguous().numpy().tobytes())
    return h.hexdigest()
def set_precision(m,arm):
    for i in (17,23):
        w=m.layers[i][weight].half()
        assert t.isfinite(w).all() and tuple(w.shape)==(2304,3072)
        if arm=='fp16':
            m.layers[i][weight]=w.float()
            emit('fp16',site=i,sha=digest(w))
        elif arm=='q16':
            x=w.float()
            s=x.abs().amax(1,keepdim=True)/16384
            assert (s>0).all()
            q=(x/s+.5).floor().to(t.int16)
            m.layers[i][weight]=q.float()*s
            emit('q16',site=i,sha=digest(q,s))
        else:raise ValueError
def layout():
    out={}
    for task in rules:
        for split,shots in [('fit',0),('val',0),('val',4),('val',8)]:
            out[f'{task}-{split}-{shots}']={
                'demos':[x['id'] for x in demos(task,shots)],
                'batches':[dict(n=len(r),tokens=sum(map(len,v)),longest=max(map(len,v)),nodes=n)
                           for r,v,n in batches(task,split,shots)]}
    return out
def main():
    assert layout()==json.loads(Path('layout.json').read_text())
    m=initialize()
    with Path('margins.jsonl').open('x') as f:
        for arm,split,shots in [('fp16','val',0),('q16','fit',0),('q16','val',0),('icl4','val',4),('icl8','val',8)]:
            if arm=='fp16' or split=='fit':set_precision(m,arm)
            for task in rules:
                for j,(items,seqs,n) in enumerate(batches(task,split,shots)):
                    start=time.monotonic()
                    p=Paths(seqs)
                    assert len(p.ids)==n
                    ms=p.margins(m,[])
                    assert t.isfinite(ms).all() and ms.numel()==len(items)
                    for r,v in zip(items,ms):
                        print(json.dumps(dict(id=r['id'],arm=arm,margin=float(v)),allow_nan=False),file=f,flush=True)
                    emit('scored',task=task,split=split,batch=j,arm=arm,n=len(items),nodes=n,
                         seconds=time.monotonic()-start,tokens=p.total)
if __name__=='__main__':main()
