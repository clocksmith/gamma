import os
from pathlib import Path
OUTPUT = Path(os.environ.get('SIXBIT_OUTPUT', '.')).resolve()
OUTPUT.mkdir(exist_ok=True, parents=True)
LITERALS = Path(__file__).resolve().parents[3]
import hashlib, json, random, sys, time
from pathlib import Path
import numpy as np
import scipy
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

def graph(s, words):
    n=len(s); f=[0]+[n+1]*n; r=[n+1]*n+[0]
    edges=[[(i+len(w),k) for k,w in enumerate(words) if s.startswith(w,i)] for i in range(n)]
    for i,arr in enumerate(edges):
        for j,k in arr: f[j]=min(f[j],f[i]+1)
    for i in range(n-1,-1,-1):
        for j,k in edges[i]: r[i]=min(r[i],r[j]+1)
    assert f[n]<=n
    return ([[(j,k) for j,k in arr if f[i]+1+r[j]==f[n]] for i,arr in enumerate(edges)],f[n])

def path(g, labels):
    e,t=g;n=len(e);good={n:None}
    for i in range(n-1,-1,-1):
        for j,k in sorted(e[i],key=lambda x:(-x[0],x[1])):
            if j in good and k in labels: good[i]=j,k;break
    if 0 not in good:return None
    i=0; ids=[]
    while i<n:i,k=good[i];ids.append(k)
    assert len(ids)==t
    return ids

def exact(gs, vocab_n, mandatory=()):
    possible=sorted(set(mandatory)|{k for e,t in gs for a in e for j,k in a})
    pos={k:i for i,k in enumerate(possible)}; m=len(pos)
    ri=[];ci=[];da=[];lo=[];hi=[];columns=m
    def A(r,c,v):ri.append(r);ci.append(c);da.append(v)
    for e,t in gs:
        offset=len(lo); n=len(e)
        vals=[1]+[0]*(n-1)+[-1];lo.extend(vals);hi.extend(vals)
        for i,ar in enumerate(e):
            for j,k in ar:
                A(offset+i,columns,1);A(offset+j,columns,-1)
                row=len(lo);lo.append(-np.inf);hi.append(0)
                A(row,columns,1);A(row,pos[k],-1);columns+=1
    matrix=coo_matrix((da,(ri,ci)),shape=(len(lo),columns)).tocsc()
    lb=np.zeros(columns); lb[[pos[k] for k in mandatory]]=1
    start=time.monotonic()
    ans=milp(np.r_[np.ones(m),np.zeros(columns-m)],integrality=np.r_[np.ones(m),np.zeros(columns-m)],
             bounds=Bounds(lb,np.ones(columns)), constraints=LinearConstraint(matrix,lo,hi),
             options={'time_limit':3.,'mip_rel_gap':0.})
    s={k for k,i in pos.items() if ans.x is not None and ans.x[i]>.5}
    return s,ans.status,getattr(ans,'mip_dual_bound',None),time.monotonic()-start

def pack(ids, labels, words, sources):
    # 32-byte membership map, 2-byte file count, 4-byte token count per file,
    # a byte-aligned payload; shared dictionary and order are prerequisites.
    labels=sorted(labels); assert len(words)==256
    width=(len(labels)-1).bit_length(); assert width>0
    mask=sum(1<<k for k in labels).to_bytes(32,'little')
    counts=len(ids).to_bytes(2,'big')+b''.join(len(x).to_bytes(4,'big') for x in ids)
    remap={k:i for i,k in enumerate(labels)}
    data=''.join(format(remap[k],f'0{width}b') for x in ids for k in x)
    padding=(-len(data))%8
    raw=mask+counts+(int(data+'0'*padding,2).to_bytes((len(data)+padding)//8,'big') if data else b'')
    actual_mask=int.from_bytes(raw[:32],'little');actual_labels=[k for k in range(256) if actual_mask>>k&1]
    nf=int.from_bytes(raw[32:34],'big'); counts=[int.from_bytes(raw[34+4*i:38+4*i],'big') for i in range(nf)]
    data=''.join(format(x,'08b') for x in raw[34+4*nf:]); ptr=0; got=[]
    for count in counts:
        j=ptr+count*width
        got.append(b''.join(words[actual_labels[int(data[i:i+width],2)]] for i in range(ptr,j,width)))
        ptr=j
    assert got==sources and len(data)-ptr<8 and not any(c=='1' for c in data[ptr:])
    return len(raw),width

def sha(x):return hashlib.sha256(x).hexdigest()
def main():
    pilot=OUTPUT
    root=LITERALS/'rewrite-v1'
    d=root/'search-v1/joint-256-start0'
    m=json.loads((d/'manifest.json').read_bytes()); words=[x.encode() for x in json.loads((d/'dictionary.json').read_bytes())]
    assert len(words)==256==len(set(words))
    files={}
    for p in m['programs']:
        data=(root/p['source_file']).read_bytes()
        assert sha(data)==p['source_sha256'] and data==b''.join(words[k] for k in p['sequence'])
        files[p['id']]=data
    assert len(files)==80
    rng=random.Random(20261130)
    batches=[sorted(rng.sample(sorted(files),n)) for n in (2,4,8,16) for _ in range(6)]
    frozen={'seed':20261130,'batches':batches,'dictionary_sha256':sha((d/'dictionary.json').read_bytes()),'manifest_sha256':sha((d/'manifest.json').read_bytes()),'scipy':scipy.__version__,'cohort':'80 exposed rewrite-v1 programs'}
    (pilot/'frozen.json').write_text(json.dumps(frozen,indent=2)+'\n')
    toy=[graph(s,['a','b','c','d','ab','bc','cd']) for s in ['abc','bcd']]
    fixed=set(range(4))|{k for g in toy for k in path(g,set(range(7)))}
    selected,status,_,_=exact(toy,7,range(4))
    assert len(fixed)==6 and status==0 and selected=={0,1,2,3,5}
    gs={i:graph(s,words) for i,s in files.items()}; out=[]
    for batch in batches:
        G=[gs[i] for i in batch];S=[files[i] for i in batch]; full=set(range(256))
        fixed_path=[path(g,full) for g in G];fixed={k for ids in fixed_path for k in ids}
        tie,status,bound,sec=exact(G,256)
        if len(tie)>len(fixed) or any(path(g,tie) is None for g in G):tie=fixed;assert status!=0
        chosen=[path(g,tie) for g in G]
        assert sum(map(len,chosen))==sum(map(len,fixed_path))
        a,w=pack(fixed_path,fixed,words,S);b,z=pack(chosen,tie,words,S)
        row=dict(files=len(S),tokens=sum(map(len,chosen)),fixed_labels=len(fixed),tie_labels=len(tie),fixed_width=w,tie_width=z,fixed_bytes=a,tie_bytes=b,status=int(status),solver_lower_bound=bound,solver_seconds=sec)
        out.append(row);print(row,flush=True)
    report={'toy':{'minimum':5,'drop_unused':6,'fixed_tokens':4},'results':out}
    (pilot/'result.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
