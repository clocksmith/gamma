"""Remove common activity before fitting a new word reader on archived states."""
import sys
import resource
from pathlib import Path
from time import perf_counter
import torch as t
import torch.nn.functional as F
import tag
from flow import inputs
from mask import runtime, emit, check, sha
from live import write

BASIS = '7d336947f5079f8f791bfcc387baad3bc455cbe4dc5ba6adf2d4cb4a9b620ef3'
ARM = ['raw', 'trim', 'clip', 'center', 'project', 'scale', 'residual', 'change']
EXTRA = [0, 32, 0, 4608, 4608, 4608, 0, 0]


def norm(x):
    return F.normalize(x, dim=1, eps=1e-8)*48


def calibrate(x, kind):
    if kind == 'trim':
        return x.square().mean(0).argsort(descending=True, stable=True)[:16].short().numpy().tobytes()
    if kind in ('center','project','scale'):
        z = x.std(dim=0).clamp_min(1e-4) if kind == 'scale' else x.mean(0)
        return z.half().numpy().tobytes()
    return b''


def prepare(xs, index, kind, params):
    x = norm(xs[index])
    check(len(params)==EXTRA[ARM.index(kind)],'params')
    if kind == 'raw':
        return x
    if kind == 'trim':
        j = t.frombuffer(bytearray(params),dtype=t.int16).long()
        check(j.unique().numel()==16 and j.min()>=0 and j.max()<x.size(1),'indices')
        x[:,j] = 0
    elif kind == 'clip':
        x = x.clamp(-1.,1.)
    elif kind in ('center','project','scale'):
        c = t.frombuffer(bytearray(params),dtype=t.float16).float()
        check(t.isfinite(c).all() and c.norm()>0,'carrier')
        if kind == 'center':
            x = x-c
        elif kind == 'scale':
            check(c.min()>0,'scale')
            x = x/c
        else:
            x = x-((x@c)/c.dot(c))[:,None]*c
    else:
        check(index in (1,2),'no previous')
        prev = norm(xs[index-1])
        if kind == 'change':
            x = x-prev
        elif kind == 'residual':
            x = x-((x*prev).sum(1)/2304)[:,None]*prev
        else:
            raise ValueError(kind)
    check(t.isfinite(x).all(), 'features')
    return norm(x)


def unpack(buf):
    check(buf[:4]==b'CAR1' and sha(buf[:-32])==buf[-32:].hex(),'digest')
    j = buf[4]
    check(j<len(ARM) and len(buf)==10005+EXTRA[j],'size')
    name,index,lag,w,b = tag.decode(buf[5:9973])
    check(name=='forward' and index<3 and lag==0,'tap')
    return index,ARM[j],buf[9973:-32],w,b


def run(root, out):
    runtime('st15_carrier','EWT_words01')
    start = perf_counter()
    check(sha((root/'forward.f32').read_bytes())==BASIS,'forward')
    xs, = tag.features(root,'forward',5996)
    splits = [inputs(s) for s in ('train','validation','dev')]
    def labels(split,queries):
        k = inputs(split,True)
        return t.tensor([tag.TAGS.index(y) for q in queries for y in k[q['id']]])
    train, val = [labels(s,q) for s,q in zip(('train','validation'),splits[:2],strict=True)]
    n,m = len(train),len(train)+len(val)
    lens = [len(x['words']) for x in splits[1]]
    check((n,m,sum(len(q['words']) for q in splits[2]))==(3855,4814,1182),'boundaries')
    emit(event='source',sha=BASIS,train=n,val=m-n)
    count = 0
    focus = norm(xs[1,:n]).square().mean(0).argsort(descending=True,stable=True)[:16]
    for index in range(3):
        sample = norm(xs[index,:n])
        e = sample.square().mean(0)/2304
        emit(event='spectrum',index=index,top=e.topk(16).values.sum().item(),
             mean=sample.mean(0).square().mean().item(),fixed=e[focus].sum().item())
        for j,kind in enumerate(ARM if index else ARM[:-2]):
            tick = perf_counter()
            side = calibrate(sample,kind)
            z = prepare(xs,index,kind,side)
            head = tag.fit(z[:n],train,'forward',index,0)
            raw = b'CAR1'+bytes([j])+head+side
            desc = raw+bytes.fromhex(sha(raw))
            arm = f'p{index+1}{kind}'
            file = out/(arm+'.car')
            with file.open('xb') as f:
                f.write(desc)
            k,mode,c,w,b = unpack(file.read_bytes())
            check((index,kind)==(k,mode),'treatment')
            x = prepare(xs,k,mode,c)
            check(t.equal(x,z),'readback')
            logits = F.linear(x[n:m],w,b)
            hits = logits.argmax(1)==val
            score = [sum(int(y.all()) for y in hits.split(lens)),int(hits.sum()),float(F.cross_entropy(logits,val))]
            if mode=='raw':
                check(score[:2]==[[0,548],[0,624],[1,748]][k],'control')
                if index==2:
                    check(sha(head)=='a7d54bd4cd3199368a8087d60e304d7ad60b1270a7f5ea49c612737b4ec26098','reader')
            rows = F.linear(x[m:],w,b).argmax(1).split([len(q['words']) for q in splits[2]])
            file = out/(arm+'.predictions')
            write(file,{q['id']:[tag.TAGS[i] for i in y] for y,q in zip(rows,splits[2],strict=True)})
            emit(event='fit',arm=arm,index=k,kind=mode,bytes=len(desc),program=sha(desc),
                 validation=score,prediction=sha(file.read_bytes()),seconds=perf_counter()-tick)
            count += 1
    check(sha((root/'forward.f32').read_bytes())==BASIS,'after')
    emit(event='complete',count=count,seconds=perf_counter()-start,
         rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
