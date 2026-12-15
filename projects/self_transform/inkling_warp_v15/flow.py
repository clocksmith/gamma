"""Change the incidence of a learned causal stencil for a fully observed input.

No checkpoint weights change. Keep every residual row in canonical order.
The lag matrix and four predecessor indices are the only switched bindings.
"""
from hashlib import sha256
from pathlib import Path
import resource
import sys
from time import perf_counter

import torch as t
from mask import check, sha, emit, runtime, attach, Resident
from common import raw
from live import read


HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'words'
ARMS = ('forward', 'mirror', 'shuffle', 'open', 'allopen', 'echo', 'backward')
ORDER = [*range(6), *list(range(6, 18))*3, *range(18, 24)]
TAPS = ('p1','p2','p3','final')
LIMIT = 384


def inputs(split, keys=False):
    file = split + ('-keys.json' if keys else '-prompts.json')
    hashes = {l.split()[1]:l.split()[0] for l in (HERE/'words/SHA256SUMS').read_text().splitlines()}
    check(split in ('train','validation','dev') and not (keys and split=='dev'),'split')
    check(sha((DATA/file).read_bytes())==hashes[file],file)
    return read(DATA/file)


def encode(tok, words, echo):
    units = [tok.encode(' '+word, add_special_tokens=False).ids for word in words]
    check(all(units),'empty token')
    if echo:
        sep = tok.encode('\n', add_special_tokens=False).ids
        check(len(sep)>0,'echo separator')
        units = units+[sep]+units
    return units


def plan(units, arm):
    order = list(range(len(units)))
    if arm in ('mirror','backward'):
        order.reverse()
    if arm=='shuffle':
        order.sort(key=lambda i:sha256(f'st15/{len(order)}/{i}'.encode()).digest())
    return order


class Graph:
    """Batching never shares a prefix or a successor between sentences."""
    def __init__(self, batch, arm):
        self.ids, self.ends = [], []
        index, groups = [], []
        for lane, (words, units) in enumerate(batch):
            pieces = []
            for ids in units:
                start = len(self.ids)
                self.ids.extend(ids)
                pieces.append(list(range(start,len(self.ids))))
            self.ends.extend([p[-1] for p in pieces[-len(words):]])
            groups.extend([lane]*sum(map(len,units)))
            for i in plan(units,arm):
                index.extend(pieces[i])
        self.n = len(groups)
        check(self.n<=LIMIT and sorted(index)==list(range(self.n)),'permutation')
        # perm[j] is the canonical row at oriented position j. Its inverse
        # rank[i] gives the oriented position of canonical row i.
        perm = t.tensor(index)
        rank = t.argsort(perm)
        lane = t.tensor(groups)
        same = lane[:,None]==lane[None,:]
        diff = rank[:,None] - rank[None,:]
        if arm in ('open','allopen'):
            diff = diff.abs()
        self.dist = diff.masked_fill(~same,-1)
        self.prev = []
        for lag in range(4):
            p = rank-lag
            idx = perm[p.clamp_min(0)]
            valid = (p>=0) & (lane==lane[idx])
            self.prev.append((t.where(valid,idx,0),valid.float()[:,None]))
        self.nbytes = self.dist.nbytes+sum(a.nbytes+b.nbytes for a,b in self.prev)

    def conv(self, x, w, dynamic=None):
        from run import Paths
        return Paths.conv(self,x,w,dynamic)


def taps(m, batch, arm):
    """Capture every word only after a complete recurrent pass."""
    from backprop import features
    normal = Graph(batch,'forward')
    variant = normal if arm in ('forward','echo') else Graph(batch,arm)
    full = arm in ('backward','allopen')
    pos, rows = 0, []
    original = m.block
    def routed(i,h,states,msg):
        nonlocal pos
        check(i==ORDER[pos],'visit order')
        use = full or 18<=pos<30
        graph = variant if use else normal
        m.dist, m.conv = graph.dist, graph.conv
        y = original(i,h,states,msg)
        pos += 1
        if pos in (18,30,42):
            rows.append(y[normal.ends].detach())
        return y
    check('block' not in vars(m),'existing block hook')
    saved = {k:vars(m)[k] for k in ('dist','conv') if k in vars(m)}
    try:
        m.block = routed
        end = features(m,normal)
        check(pos==48 and len(rows)==3,'missing pass')
        rows.append(end.detach())
    finally:
        del m.block
        for k in ('dist','conv'):
            if k in saved:
                setattr(m,k,saved[k])
            elif k in vars(m):
                delattr(m,k)
    check(all(t.isfinite(x).all() for x in rows),'nonfinite features')
    return t.stack(rows), normal.n, normal.nbytes+(variant is not normal)*variant.nbytes


def batches(tok, data, echo):
    batch, size = [], 0
    for q in data:
        units = encode(tok,q['words'],echo)
        n = sum(map(len,units))
        check(0<n<=LIMIT, 'span')
        if size+n>LIMIT:
            yield batch
            batch, size = [], 0
        batch.append((q['words'],units))
        size += n
    if batch:
        yield batch


def validate_graph(tok, data):
    from run import Paths
    sample = data[:3]
    batch = [(q['words'],encode(tok,q['words'],False)) for q in sample]
    d = Graph(batch,'mirror')
    x = t.arange(float(d.n)).view(d.n,1)
    check(t.equal(d.dist.diag(), t.zeros(d.n,dtype=t.long)),'self')
    # Check against executing the words explicitly in reversed order.
    start = 0
    for words,units in batch:
        ix = [p for u in reversed([list(range(sum(map(len,units[:j])),sum(map(len,units[:j+1]))))
                                  for j in range(len(units))]) for p in u]
        sz = len(ix)
        p = t.tensor(ix)+start
        check(t.equal(d.dist[p][:,p].clamp_min(-1), Paths([list(range(sz))]).dist),'direction')
        check((d.dist[p,:start]<0).all() and (d.dist[p,start+sz:]<0).all(),'cross sentence')
        for lag,(v,mask) in enumerate(d.prev):
            check(t.equal(v[p[lag:]],p[:sz-lag]) and mask[p].sum()==sz-lag,'predecessor')
        start += sz
    # A shared feature prefix across two independently addressed rows must not
    # cause a shared key. No value readout is used as a training target here.
    check(start==len(x),'spans')


def main(out, arms):
    runtime('st15_words','English_EWT_train_validation_dev')
    tok = attach()
    splits = {s:inputs(s) for s in ('train','validation','dev')}
    data = sum(splits.values(),[])
    validate_graph(tok, data)
    for echo in (False,True):
        lengths = [sum(len(row) for _,u in b for row in u) for b in batches(tok,data,echo)]
        emit(event='coverage',echo=echo,batches=len(lengths),max=max(lengths),tokens=sum(lengths))
    if arms==['check']:
        return
    check(arms and all(a in ARMS for a in arms) and len(set(arms))==len(arms),'arms')
    resident = Resident(tok)
    for arm in arms:
        begin = perf_counter()
        tokens, peak = 0,0
        chunks = []
        for i,b in enumerate(batches(tok,data,arm=='echo')):
            x,n,bytes_used = taps(resident.model,b,arm)
            chunks.append(x)
            tokens += n
            peak = max(peak,bytes_used)
            emit(event='chunk',index=i,arm=arm,items=len(b),tokens=n,elapsed=round(perf_counter()-begin,3))
        features = t.cat(chunks,1).contiguous()
        check(features.shape==(4,5996,2304),'word count')
        elapsed = perf_counter()-begin
        file = out/(arm+'.f32')
        with file.open('xb') as f:
            f.write(raw(features))
        emit(event='features',arm=arm,sha=sha(raw(features)),bytes=features.nbytes,
             graph_bytes=peak,seconds=elapsed,tokens=tokens,word_count=features.size(1),
             pass_hashes=[sha(raw(h)) for h in features],rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        del x,features,chunks
        resident.verify(arm,full=True)
    emit(event='complete',count=len(arms))


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),sys.argv[2:])
