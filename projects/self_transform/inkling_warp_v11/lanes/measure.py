"""One loaded 200,058-row BF16 head. All score comparisons here are on coefficients."""
from contract import *
from resident_rows import Resident,library,coefficients,now
import gc,resource,time

def trace(kind,**fields):print(json.dumps(dict(event=kind,**fields),allow_nan=False),flush=True)

def rejected(w,where,lib,files,meta,ids):
    class Broken:
        def read_bytes(self):
            p=bytearray(files[A].read_bytes())
            p[90]^=1
            return bytes(p)
    def bad(f):
        was=F.digest(w,ids)
        try:f()
        except ValueError as err:
            check(F.digest(w,ids)==was,'rejection wrote words')
            return str(err)
        raise AssertionError('malformed operation accepted')
    x=Resident(lib,w,where,meta,ids)
    answers=[bad(lambda:Resident(lib,w,'unknown',meta,ids)),
             bad(lambda:x.install(A,Broken())),bad(lambda:x.install(A,files[C])),
             bad(lambda:x.remove(A)),bad(lambda:x.install(-1,files[A]))]
    w[ids[-1],-1]^=4096
    answers.append(bad(lambda:Resident(lib,w,where,meta,ids)))
    w[ids[-1],-1]^=4096
    x.install(A,files[A])
    answers.append(bad(lambda:x.install(A,files[A])))
    w[ids[-1],-1]^=1
    answers.append(bad(lambda:x.remove(A)))
    w[ids[-1],-1]^=1
    x.remove(A)
    check(x.hash()==x.ref[0],'negative tests failed')
    return answers

def measure(state,previous,dest,i,files,meta):
    k=(previous^dest).bit_length()-1
    row=state.install(k,files[k]) if dest&(1<<k) else state.remove(k)
    check(row['active']==dest and row['sha']==meta['states'][state.layout][dest],'postcondition')
    reads=[]
    for slot in ([j for j in range(3) if dest&(1<<j)] if dest else [-1]):
        t0=now()
        y,_=state.read(slot)
        reading=now()-t0
        stamp=sha(y)
        check(stamp==meta['readouts'][1+slot],'output')
        del y
        body=None
        if slot>=0:
            y,z=state.read(slot,True)
            body=sha(z)
            check(sha(y)==stamp and body==meta['body'][slot],'payload reconstruction')
            del y,z
        reads.append(dict(slot=slot,read_ns=reading,sha=stamp,body=body))
    trace('step',mode=state.layout,i=i,source=previous,reads=reads,**row)

def plain(w,lib,files,meta,ids,previous,dest,i):
    t0=now()
    k=(previous^dest).bit_length()-1
    if dest&(1<<k):
        b=files[k].read_bytes()
        validate(k,b,meta['packets'][k])
        plain.active[k]=b
    else:del plain.active[k]
    elapsed=now()-t0
    check(sum(1<<x for x in plain.active)==dest,'external routing')
    reads=[]
    for j in (list(sorted(plain.active)) if plain.active else [-1]):
        t0=now()
        mat,_=coefficients(lib,w,ids,'external',j,plain.active.get(j))
        t1=now()
        digest=sha(mat)
        check(digest==meta['readouts'][j+1],'external readout')
        del mat
        reads.append(dict(slot=j,read_ns=t1-t0,sha=digest))
    trace('outside',i=i,source=previous,active=dest,ns=elapsed,reads=reads)
plain.active={}

def expanded(w,lib,files,meta,ids):
    begin=now()
    arrays=[]
    for j,file in enumerate(files):
        b=file.read_bytes()
        validate(j,b,meta['packets'][j])
        a,_=coefficients(lib,w,ids,'external',j,b)
        check(sha(a)==meta['readouts'][j+1],'wrong expansion')
        arrays.append(a)
    elapsed=now()-begin
    del a,b
    timed=[]
    for j in range(300):
        tick=now()
        selected=arrays[j%3]
        end=now()
        check(selected is arrays[j%3],'wrong selection')
        timed.append(end-tick)
    trace('expanded',build_ns=elapsed,read_ns=timed,storage=sum(item.nbytes for item in arrays))

def main():
    started=now()
    files,pins=selected()
    base=read('targets.json')
    lib=library('./rows.so')
    check(pins==base['packets'],'locked artifacts')
    w=full_head(Path(os.environ['MODEL']))
    check(F.digest(w,IDS)==LOCAL,'initial')
    trace('head',sha=ROOT,words=w.size,marked=D*K,load_ns=now()-started,base=LOCAL)
    for layout in KINDS:
        trace('rejections',mode=layout,cases=rejected(w,layout,lib,files,base,IDS))
    gc.collect()
    handles={layout:Resident(lib,w,layout,base,IDS) for layout in KINDS}
    trace('prepared',shared=handles['lanes'].w is handles['compact'].w)
    # Latin alternation by cycle. No other owner can operate until the base is restored.
    for cycle in range(10):
        ordering=['lanes','compact','external']
        if cycle&1:ordering.reverse()
        front=cycle%3
        for layout in ordering[front:]+ordering[:front]:
            check(F.digest(w,IDS)==LOCAL,'active during owner change')
            before=0
            for n in range(10):
                i=cycle*10+n
                dest=ROUTE[i]
                if layout=='external':plain(w,lib,files,base,IDS,before,dest,i)
                else:measure(handles[layout],before,dest,i,files,base)
                before=dest
            check(before==0 and not plain.active and F.digest(w,IDS)==LOCAL,'cycle')
    del handles
    expanded(w,lib,files,base,IDS)
    start=now()
    final=sha(w)
    check(final==ROOT,'whole tensor')
    trace('done',sha=final,final_ns=now()-start,total_ns=now()-started,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

if __name__=='__main__':main()
