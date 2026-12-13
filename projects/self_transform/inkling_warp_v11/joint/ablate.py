"""Every single and two-adapter multiset on the original 16 joint cases."""
from pathlib import Path
import time,json,hashlib
from run import initialize,Paths,encode,read,data,t,emit

STREAM='intake+appeal'
ARMS=('base','A','B','R','AA','AB','AR','BB','BR','RR','BA')
SOURCES={'A':'intake','B':'appeal','R':'release'}

def run(m,items,stream,adapters,fp):
    if len(items)!=16 or len({r['id'] for r in items})!=len(items):
        raise ValueError('wrong input count')
    for arm in ARMS:
        before=time.monotonic()
        active=[] if arm=='base' else [adapters[k] for k in arm]
        values=stream.margins(m,active)
        if tuple(values.shape)!=(16,) or not t.isfinite(values).all():
            raise ArithmeticError('invalid margins')
        scores=values.tolist()
        elapsed=time.monotonic()-before
        for uid,r in zip(items,scores,strict=True):
            print(json.dumps(dict(arm=arm,id=uid['id'],margin=r),allow_nan=False),file=fp)
        fp.flush()
        emit('condition',arm=arm,n=len(scores),active=len(active),seconds=elapsed)
        m.active=[]

def main():
    start=time.monotonic()
    m=initialize()
    begin=time.monotonic()
    adapters={label:read(name) for label,name in SOURCES.items()}
    used=sum(v.numel()*v.element_size() for x in adapters.values() for a,b in x.values() for v in (a,b))
    emit('adapters',bytes=used,sha={k:hashlib.sha256(Path(n+'.f32').read_bytes()).hexdigest()
         for k,n in SOURCES.items()},seconds=time.monotonic()-begin)
    begin=time.monotonic()
    items=[{'id':r['id'],'flags':r['flags']} for r in data('validation')[STREAM]]
    seqs=[encode(STREAM,row['flags'],0) for row in items]
    p=Paths(seqs)
    emit('packed',nodes=len(p.ids),tokens=p.total,longest=max(map(len,seqs)),seconds=time.monotonic()-begin)
    with Path('ablation.jsonl').open('x') as fp, t.no_grad():
        run(m,items,p,adapters,fp)
    emit('done',seconds=time.monotonic()-start)

if __name__=='__main__':main()
