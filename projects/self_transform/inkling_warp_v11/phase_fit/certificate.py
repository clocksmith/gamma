"""Replay all lower certificates in signed integer arithmetic and check actual tables.
The optimizer, LP tables, alternate class generator and cost routines are not imported.
"""
from pathlib import Path
import json,math
import classes
import numpy as np

DEG=10**6


def require(x):
    if not x:raise ValueError('uncertified interval')


def load(p):return json.loads(Path(p).read_bytes())


def decode(pts,wire):
    u=bytes.fromhex(wire)
    require(len(u)==(len(pts)+1)//2 and (len(pts)%2==0 or u[-1]<16))
    z=[1+0j,1j,-1+0j,-1j]
    code=[]
    for i,(a,b,c,d) in enumerate(pts):
        m=(u[i//2]>>(4*(i%2)))&15
        left=z.index(z[a]*(-1)**b*z[m%4])
        right=z.index(z[c]*(-1)**d*z[m//4])
        code.append(left+4*right)
    return code


def charge(table,dist):
    n=len(table)
    require(dist.shape==(n,n) and set(table)==set(range(16)))
    total=np.zeros(n,'i8')
    for q in range(16):
        price=dist[np.asarray(table)==q].min(0)
        require(price.max()<=4)
        total+=price
    return total


def maximum(dual,counts,units,columns):
    require(counts.min()>=0 and counts.max()<=200000000 and counts.dtype==np.int64)
    require(dual.dtype==np.int64 and dual.max()<=10**17 and dual.min()>=-10**17)
    # At most 16 members in a class, 81 in the total. Use Python integers
    # for totals. All per-class sums below fit even before cancellation.
    z=units@counts
    lhs=np.zeros(len(units),'i8')
    for ids in columns:
        idx=ids!=-1
        lhs[idx]+=dual[ids[idx]]
    require(int(z.max())<=800000000 and np.all(lhs<=DEG*z))
    return (sum(map(int,dual))+DEG-1)//DEG


def grade_t(t):
    pts=classes.observed(t)
    size=len(pts)
    d=np.array([[classes.dist(p,q) for p in pts] for q in pts],'i8')
    enum=list(classes.candidate_classes(t,pts))
    degrees=max(map(len,enum))
    parts=np.full((len(enum),degrees),-1,'i4')
    units=np.empty((len(enum),size),'i8')
    for i,items in enumerate(enum):
        parts[i,:len(items)]=items
        units[i]=d[list(items)].min(0)
    record=load('../phase_four/classes.json')[t-2]
    require(degrees<=16 and units.max()<=4 and len(enum)==record['partitions'])
    code=record['code']
    fixed=charge(code,d)
    require(record['bound'][0]==int(fixed.sum()))
    fallback=np.sort(d,axis=0)[:16].sum(0)
    start={2:0,3:36,4:90}[t]
    rows=[]
    for mask in range(1,16):
        h=load('../phase_many/observed/s%02d.json'%mask)['histogram']
        weights=np.asarray(h[start:start+size],dtype='i8')
        require(len(h)==171 and all(type(x)==int and x>=0 for x in h) and sum(h)<200000000)
        record=load('prices/t%d-state%02d.json'%(t,mask))
        require(record['t']==t and record['mask']==mask and all(type(x)==int for x in record['dual']))
        price=maximum(np.array(record['dual'],'i8'),weights,units,parts.T)
        free=int(min(weights)*fixed.sum()+fallback@(weights-min(weights)))
        require(free==record['uniform'])
        floor=max(price,free)
        z=charge(decode(pts,record['turns']),d)
        if mask==1:transfer=z
        upper=int(z@weights)
        cap=int(fixed@weights)
        require(floor==record['lower'] and floor<=upper==record['upper'] and upper<=cap==record['ordinary'])
        rows.append(dict(floor=floor,phase=cap,fit=upper,transfer=int(transfer@weights)))
    return rows


def grade():
    trial=load('trial.json')
    require(0<trial['seconds']<3600 and 0<trial['peak']<2*2**30)
    ref=load('../phase_groups/physical.json')
    costs=[grade_t(t) for t in range(2,5)]
    out=[]
    for m in range(1,16):
        v=ref['rows'][m-1]
        sums={k:sum(d[m-1][k] for d in costs) for k in costs[0][0]}
        require(v['mask']==m and sums['phase']==v['phase'] and 0<sums['floor']<=sums['fit'])
        win=v['single']-sums['fit']
        best=v['single']-sums['floor']
        certainty='witness' if win>=16*10**6 else 'excluded' if best<16*10**6 else 'unknown'
        out.append(dict(mask=m,status=certainty,max_gain=best,saving=win,product=v['single'],**sums))
    def test(name):
        return all(400*v[name]<=401*v['floor'] for v in out)
    strict=all(v['transfer']<v['phase'] for v in out[1:])
    return dict(A=out[0]['status'],fixed_close=test('phase'),fit_close=test('fit'),
           transfer_all=strict,closed=sum(v['floor']==v['fit'] for v in out),states=out)


if __name__=='__main__':print(json.dumps(grade(),indent=2,sort_keys=True))
