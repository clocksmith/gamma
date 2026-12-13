"""Enrollment only. Read no blind inputs and fit no weight changes."""
from run import initialize, t, Paths, emit, tokenizer
from pathlib import Path
import time, json, hashlib
folder=Path('cp01')
def read(key):
    return json.loads((folder/(key+'.json')).read_text())
def heuristic(r):
    s=r['text']
    return {'S1':'corrupted' not in s, 'S2':'unknown' in s, 'S3':'after' not in s, 'S4':'Veto active' not in s}[r['task']]
def ids(prompt,r):
    msg=f"<|message_system|><|content_text|>{prompt} Reply YES or NO.<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|><|content_text|>{r['text']}<|end_message|><|message_model|><|content_text|>"
    return tokenizer.encode(msg).ids
def digest(*xs):
    h=hashlib.sha256()
    for x in xs:h.update(x.contiguous().numpy().tobytes())
    return h.hexdigest()
def quantize(m):
    for i in (17,23):
        key='self_attn.o_proj.linear.weight'
        w=m.layers[i][key]
        s=w.abs().amax(1,keepdim=True)/16384
        assert (s>0).all() and tuple(w.shape)==(2304,3072)
        q=(w/s+.5).floor().to(t.int16)
        m.layers[i][key]=q.float()*s
        emit('lattice',site=i,sha=digest(q,s),max_abs_error=float((q.float()*s-w).abs().max()),scale_bytes=s.numel()*4)
def main():
    tasks=read('tasks')
    rows=read('data')
    m=initialize()
    key='self_attn.o_proj.linear.weight'
    for i in (17,23):
        m.layers[i][key]=m.layers[i][key].half().float()
        emit('fp16',site=i,sha=digest(m.layers[i][key].half()))
    with (folder/'scores.jsonl').open('x') as f:
        def record(r,arm,v):
            print(json.dumps(dict(id=r['id'],arm=arm,margin=float(v)),allow_nan=False),file=f,flush=True)
        for r in rows:
            if r['split']=='val':record(r,'heuristic',1 if heuristic(r) else -1)
        for arm,split in [('fp16','val'),('q16','fit'),('q16','val')]:
            if (arm,split)==('q16','fit'):quantize(m)
            for name,prompt in tasks.items():
                subset=[r for r in rows if r['task']==name and r['split']==split]
                assert len(subset)==32
                start=time.monotonic()
                seqs=[ids(prompt,r) for r in subset]
                for a in range(0,32,16):
                    p=Paths(seqs[a:a+16])
                    values=p.margins(m,[])
                    assert t.isfinite(values).all()
                    for r,v in zip(subset[a:a+16],values):record(r,arm,v)
                    emit('scored',task=name,arm=arm,split=split,offset=a,nodes=len(p.ids),tokens=p.total,elapsed=time.monotonic()-start)
if __name__=='__main__':main()
