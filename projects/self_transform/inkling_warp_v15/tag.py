"""Same processor and complete serializable readout budget on every word stream."""
from pathlib import Path
from time import perf_counter
import struct
import sys
import torch as t
import torch.nn.functional as F
from flow import ARMS, TAPS, inputs
from mask import emit, check, runtime, sha
from live import write


TAGS = "ADJ ADP ADV AUX CCONJ DET INTJ NOUN NUM PART PRON PROPN PUNCT SCONJ SYM VERB X".split()
MODES = ARMS+('lookahead','twoway')
HEADER = struct.Struct('<4sBBBB')
WIDTH = 2304


def features(root, mode, size):
    def read(key):
        f = root/(key+'.f32')
        check(f.stat().st_size==4*size*WIDTH*4, 'features')
        return t.from_file(str(f),size=4*size*WIDTH).view(4,size,WIDTH)
    if mode=='twoway':
        return (read('forward'),read('backward'))
    return (read('forward' if mode=='lookahead' else mode),)


def transform(mode, xs, tap, lag, lens):
    norm=lambda h:F.normalize(h.float(),dim=1,eps=1e-8)*48
    x=norm(xs[0][tap])
    if mode=='twoway':
        return norm(x+norm(xs[1][tap]))
    if mode=='lookahead':
        idx=[]
        for n in lens:
            start=len(idx)
            idx.extend(start+min(n-1,i+lag) for i in range(n))
        return norm(x+x[idx])
    return x


def quant(w):
    scale=(w.detach().abs().mean(1,keepdim=True)*.63).clamp_min(1e-8)
    q=((w.detach()/scale+3)*.5).round().clamp(0,3).to(t.uint8)
    return q,scale


def decode(blob):
    check(len(blob)==9968 and sha(blob[:-32])==blob[-32:].hex(),'payload')
    magic,idx,tap,lag,version = HEADER.unpack_from(blob)
    check(magic==b'POS1' and version==1 and idx<len(MODES) and tap<4,'format')
    mode = MODES[idx]
    check(lag in ((1,2) if mode=='lookahead' else (0,)), 'lag')
    buf=bytearray(blob[HEADER.size:-32])
    scale,bias=t.frombuffer(buf,dtype=t.float32,count=34).view(2,17)
    data=t.frombuffer(buf,dtype=t.uint8,offset=136)
    q=t.stack([(data>>(j*2))&3 for j in range(4)],dim=1).reshape(17,WIDTH)
    check(t.isfinite(scale).all() and t.isfinite(bias).all() and (scale>0).all(),'nonfinite')
    return mode,tap,lag,(2*q.float()-3)*scale[:,None],bias


def pack(w,b,mode,tap,lag):
    q,s=quant(w)
    z=q.reshape(-1,4)
    codes=(z[:,0]|(z[:,1]<<2)|(z[:,2]<<4)|(z[:,3]<<6)).numpy().tobytes()
    buf=HEADER.pack(b'POS1',MODES.index(mode),tap,lag,1)+s.numpy().tobytes()+b.detach().numpy().tobytes()+codes
    return buf+bytes.fromhex(sha(buf))


def fit(train,target,mode,tap,lag):
    w=t.zeros((17,WIDTH),requires_grad=True)
    bias=t.zeros(17,requires_grad=True)
    opt=t.optim.Adam([dict(params=[w],lr=.0025),dict(params=[bias],lr=.035)],foreach=False)
    for step in range(80):
        if step==60:
            for group in opt.param_groups:
                group['lr']*=.25
        z=w
        if step>=20:
            q,s=quant(w)
            z=w+((q.float()*2-3)*s-w.detach())
        loss=F.cross_entropy(F.linear(train,z,bias),target)+.35*w.square().sum()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    return pack(w,bias,mode,tap,lag)


def readout(root,out,mode,splits,keys):
    begin=perf_counter()
    lens=[len(q['words']) for split in splits for q in split]
    def labels(items,key):
        return t.tensor([TAGS.index(y) for q in items for y in key[q['id']]])
    train,val=[labels(a,k) for a,k in zip(splits[:2],keys,strict=True)]
    n,m=len(train),len(train)+len(val)
    sizes=[len(q['words']) for q in splits[1]]
    xs=features(root,mode,sum(lens))
    best=None
    for tap in range(len(TAPS)):
        for lag in ((1,2) if mode=='lookahead' else (0,)):
            f=transform(mode,xs,tap,lag,lens)
            blob=fit(f[:n],train,mode,tap,lag)
            _,_,_,w,b=decode(blob)
            score=F.linear(f[n:m],w,b)
            good=score.argmax(1)==val
            rank=(sum(int(v.all()) for v in good.split(sizes)),int(good.sum()),-float(F.cross_entropy(score,val)))
            emit(event='tune',arm=mode,tap=tap,lag=lag,validation=rank)
            if best is None or rank>best[0]:
                best=rank,blob
    path=out/(mode+'.tag')
    with path.open('xb') as stream:
        stream.write(best[1])
    packet=path.read_bytes()
    name,tap,lag,w,b=decode(packet)
    check(name==mode and packet==best[1], 'readback')
    ids=F.linear(transform(mode,xs,tap,lag,lens)[m:],w,b).argmax(1).tolist()
    pred={}
    i=0
    for q in splits[-1]:
        j=i+len(q['words'])
        pred[q['id']]=[TAGS[k] for k in ids[i:j]]
        i=j
    check(i==len(ids)==1182,'count')
    result=out/(mode+'.predictions')
    write(result,pred)
    emit(event='prediction',arm=mode,bytes=len(packet),program=sha(packet),tap=TAPS[tap],lag=lag,
         sha=sha(result.read_bytes()),seconds=perf_counter()-begin,validation=best[0])


def main(root,out,modes):
    runtime('st15_tag','English_EWT_word_states')
    check(modes and all(m in MODES for m in modes),'mode')
    splits=[inputs(s) for s in ('train','validation','dev')]
    keys=[inputs(s,True) for s in ('train','validation')]
    for mode in modes:
        readout(root,out,mode,splits,keys)
    emit(event='complete',count=len(modes))


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),sys.argv[3:])
