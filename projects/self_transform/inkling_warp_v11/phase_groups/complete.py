"""Second traversal, using corner-label quotients. Emits the cost of every
distinct empirical comparator and one witness for that profile. No model inputs."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
import cross_group as cg
import profiles as pi
from index_two import need,validate

def read(p):
    return json.loads(Path(p).read_bytes())

def unpack(raw):
    b=bytes.fromhex(raw)
    need(len(b)==256)
    x=tuple(tuple(b[j:j+16]) for j in range(0,256,16))
    validate(x)
    return x

def masks(i):
    return [m for m in range(16) if m.bit_count()>=2 and (i>=5 or m in (12,14,15))]

def represent(groups):
    text=Path('products.txt').read_text()
    need(text.startswith(Path('../phase_four/groups.txt').read_text()))
    records={}
    for line in text.splitlines():
        i,m,r,*v=map(int,line.split())
        entry=records.setdefault((i,m),{})
        need(r in (0,1) and r not in entry)
        entry[r]=v
    need(set(records)=={(i,m) for i in range(14) for m in masks(i)})
    # Isolated command-line process. Only the table supplier changes.
    need(all(groups[i]==cg.group(i) for i in range(6)))
    cg.quotients.cache_clear()
    cg.group=groups.__getitem__
    results=[]
    for i in range(14):
        total=sum(cg.check(i,m,records[i,m]) for m in masks(i))
        out=dict(orbits=len(cg.quotients(i)),tested=total,shapes={})
        for t in range(2,5):
            rows=[records[i,m] for m in masks(i) if m.bit_count()==t]
            out['shapes'][str(t)]={}
            for kind in (0,1):
                out['shapes'][str(t)][str(kind)]=dict(total=sum(r[kind][0] for r in rows),
                    best=[min(r[kind][v] for r in rows) for v in (1,2)])
        results.append(out)
        print('group',i, total,flush=True,file=sys.stderr)
    need({str(k):results[k] for k in range(6)}==read('../phase_four/counts.json'))
    return results

def all_profiles(t,group_records,ref):
    price,average,pts,h=pi.scoring(t)
    order=pi.transformations(t,pts)
    least={}
    counts=[]
    best4=[]
    unions=[]
    for i,entry in enumerate(group_records):
        checked=0
        seen={}
        for m in masks(i):
            if m.bit_count()!=t:continue
            x=cg.layout(m)
            for law,repeat in cg.quotients(i).items():
                for end,_ in cg.allowed(m,law):
                    checked+=repeat
                    code=pi.lookup(x,law,end)
                    cost=price(code)
                    if cost not in seen:seen[cost]=code
        record=entry['shapes'][str(t)]['1']
        need(checked==record['total'])
        need(list(map(min,zip(*(average(k) for k in seen))))==record['best'])
        counts.append(len(seen))
        best4.append(min(key[40] for key in seen) if t==4 else None)
        for key,table in seen.items():
            for j,p in enumerate(np.frombuffer(key,'u1')[order]):
                k=p.tobytes()
                if k not in least:
                    witness=np.frombuffer(table,'u1')[order[j]].tobytes()
                    need(price(witness)==k)
                    least[k]=(i,witness)
        unions.append(len(least))
        if i==5:need(len(least)==ref['profiles'])
    # One cost byte per physical start, then an index and an attaining table.
    keys=sorted(least)
    packet=b''.join(k+bytes([least[k][0]])+least[k][1] for k in keys)
    Path('all%d.bin'%t).write_bytes(packet)
    corner=np.frombuffer(bytes(map(min,zip(*keys,strict=True))),'u1')
    need(np.all(corner[h==0]==32))
    low=[]
    for j in range(t+1):
        here=corner[h==j]
        need(here.min()==here.max())
        low.append(int(here.min()))
    return dict(counts=counts,growth=unions,middle=best4,pointwise=low,bytes=len(packet),
                sha=hashlib.sha256(packet).hexdigest(),t=t)

def main(mode):
    groups=[unpack(s) for s in read('extensions.json')[-1]['tables']]
    need(len(groups)==14)
    if mode=='input':
        for g in groups:
            for line in g:print(*line)
        return
    need(mode=='check')
    records=represent(groups)
    prices=read('../phase_prices/profiles.json')
    variants=[all_profiles(t,records,prices[t-2]) for t in range(2,5)]
    print(json.dumps(dict(groups=records,profiles=variants),sort_keys=True,indent=1))

if __name__=='__main__':main(sys.argv[1])
