"""Independent single-record readers. All model inputs take only text and the task."""
import json,sys,hashlib,time
from pathlib import Path
from make import rules
from role import canon
from lexical import predict

QUESTIONS={
    'focused':rules['S3'],
    'actual':'Was TARGET actually granted access by the final decision? A pass, key or entry authorization counts. Ignore recommendations.',
    'majority':'Did at least two of Site, Finance and Safety vote for admitting TARGET? Ignore the actual outcome.',
    **{name:f'Did the {name} inspector vote in favor of access for TARGET? Ignore other votes and the final decision.' for name in ('Site','Finance','Safety')}
}

def text_scores(cases):
    fit=[r for r in cases if r['split']=='fit']
    val=[r for r in cases if r['split']=='val']
    for prefix,transform in [('',lambda x:x),('role_',canon)]:
        xs=[dict(text=transform(r['text']),gold=r['gold'],pair=r['pair']) for r in fit]
        for arm,z in predict(xs,[transform(r['text']) for r in val]).items():
            for r,v in zip(val,z,strict=True):
                yield dict(id=r['id'],arm=prefix+arm,margin=round(float(v),10))

def chunk(queries):
    from screen import encode
    rows=[];seen=set()
    for uid,text,prompt in queries:
        seq=encode(prompt,text)
        assert 0<len(seq)<=512
        prefixes={tuple(seq[:j]) for j in range(1,len(seq)+1)}
        if len(seen|prefixes)>820:
            yield rows,len(seen)
            rows=[];seen=set()
        rows.append((uid,seq))
        seen.update(prefixes)
    if rows:yield rows,len(seen)

def extra(arm):
    records=json.loads(Path('data.json').read_text())
    return chunk((r['id'],canon(r['text'])+' Decide for TARGET.',QUESTIONS[arm])
                 for r in records if r['split']=='val')

def layout():
    from screen import layout as main
    out=main()
    for arm in QUESTIONS:
        out[arm]=[dict(ids=[item[0] for item in batch],nodes=n,tokens=sum(len(item[1]) for item in batch),
                       longest=max(len(item[1]) for item in batch)) for batch,n in extra(arm)]
    return out

def execute():
    from screen import initialize,set_precision,Paths,emit,batches,t
    expected=json.loads(Path('layout.json').read_text())
    assert layout()==expected
    m=initialize()
    def store(f,arm,split,j,ids,seqs,n):
        start=time.monotonic_ns()
        p=Paths(seqs)
        assert n==len(p.ids)
        middle=time.monotonic_ns()
        results=p.margins(m,[])
        stop=time.monotonic_ns()
        assert results.numel()==len(ids) and t.isfinite(results).all()
        for uid,v in zip(ids,results.tolist(),strict=True):
            print(json.dumps(dict(id=uid,arm=arm,margin=v),allow_nan=False),file=f,flush=True)
        emit('scored',arm=arm,split=split,j=j,ids=ids,prep_ns=middle-start,
             forward_ns=stop-middle,nodes=n,tokens=p.total)
    with open('margins.jsonl','x') as f:
        for arm,split,shots in [('fp16','val',0),('q16','fit',0),('q16','val',0),('icl4','val',4),('icl8','val',8)]:
            if arm=='fp16' or split=='fit':set_precision(m,arm)
            for j,(items,seqs,n) in enumerate(batches('S3',split,shots)):
                store(f,arm,split,j,[r['id'] for r in items],seqs,n)
        for arm in QUESTIONS:
            for j,(batch,n) in enumerate(extra(arm)):
                store(f,arm,'val',j,[r[0] for r in batch],[r[1] for r in batch],n)
    emit('done')

if __name__=='__main__':
    if sys.argv[1]=='layout':
        from tokenizers import Tokenizer
        from types import SimpleNamespace
        path=Path(sys.argv[2])
        assert hashlib.sha256(path.read_bytes()).hexdigest()=='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
        sys.modules['run']=SimpleNamespace(t=None,Paths=None,initialize=None,emit=None,tokenizer=Tokenizer.from_file(str(path)))
        print(json.dumps(layout(),indent=2))
    elif sys.argv[1]=='text':
        for row in text_scores(json.loads(Path('data.json').read_text())):
            print(json.dumps(row,allow_nan=False))
    elif sys.argv[1]=='run':execute()
    else:raise ValueError
