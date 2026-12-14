"""Read-only recount. Uses only exposed input checksums and scalar receipts.
No imports from the writer, traversal, inference runtime or test harness.
"""
from pathlib import Path
from hashlib import sha256
import struct,json,statistics,math


def need(ok):
    if not ok:raise ValueError('invalid installation receipt')


def unique(fields):
    d=dict(fields)
    need(len(d)==len(fields))
    return d


def read(f):
    return json.loads(Path(f).read_bytes(),object_pairs_hook=unique)


def checksum(q):
    return sha256(q).hexdigest()


def stable(row):
    return checksum(json.dumps(row,sort_keys=True,allow_nan=False).encode())


def fixed(x):
    return type(x) in (float,int) and math.isfinite(x) and x>=0


def valid(x):
    return type(x)==str and len(x)==64 and x==bytes.fromhex(x).hex()


def defined():
    inv=read('../phase_many/observed/inventory.json')
    rows=read('../phase_many/verdict.json')
    g=read('../phase_groups/physical.json')
    end=read('archive/conclusion.json')
    data=Path('decoder.bin').read_bytes()
    need(len(data)==1376 and checksum(data)==end['decoder'] and g['eligible'])
    need(rows['all_fit'] and end['initial']==inv['initial'] and len(end['initial'])==144
         and end['length']==inv['length']==71500900 and end['sha']==inv['sha'])
    need(0<end['total_s']<21600 and 0<end['rss']<6*2**30 and len(inv['hashes'])==4)
    return inv,end,g


def allocation(n,length):
    rec=read('../phase_many/observed/s%02d.json'%n)
    f=Path('../phase_many/observed/strips-%02d.bin'%n)
    buf=f.read_bytes()
    need(len(buf)==4080*12 and rec['mask']==n and rec['shape_sha']==checksum(buf))
    items=list(struct.iter_unpack('<III',buf))
    widths=[1024,3072,2304,3072,384,1024]*24
    avail=length+rec['spare']
    cumulative=0
    ends=[0]
    split=[]
    k=0
    for h in widths:
        start=ends[-1]
        total=bits=bytes_=0
        for _ in range(h//64):
            count,gross,need_bits=items[k]
            k+=1
            charge=(need_bits+7)//8
            bits+=need_bits
            bytes_+=charge
            total+=count
            cumulative+=gross-charge-133
            ends.append(cumulative*length//avail)
        split.append((total,bits,bytes_,ends[-1]-start,h//64))
    need(k==4080 and ends[-1]==length and cumulative==avail)
    return rec,split,checksum(struct.pack('<4081I',*ends))


def distribution(x):
    seq=sorted(x)
    return dict(total=sum(x),median=statistics.median(x),p90=seq[math.ceil(len(x)*.9)-1],
                peak=max(x),minimum=seq[0])


def assess(a,inv,end,alloc):
    path=[0,1,3,7,15,14,12,8,0,8,12,14,10,11,9,13,5,4,6,2,0]
    seen={}
    table={}
    base=end['initial']
    parts=['read_s','unpack_s','plan_s','preflight_s','commit_s','total_s']
    summary={k:[] for k in parts}
    peaks={k:0 for k in ('parent','child','combined','rank_buffer','choice_tables')}
    for i,(before,m) in enumerate(zip(path,path[1:])):
        x=read('archive/%d-%02d.json'%(a,i))
        need(x['arm']==a and x['old']==before and x['new']==m and x['frame']==inv['sha']
             and x['adapters']==inv['hashes'] and len(x['installed'])==144 and all(map(valid,x['installed'])))
        need(all(fixed(x[k]) for k in parts) and abs(x['total_s']-sum(x[k] for k in parts[:-1]))<1.e-5)
        need(bool(before)==bool(x['child']) and 0<x['parent']<=end['rss'] and
             x['parent']+x['child']<6*2**30 and bool(x['choice_tables'])==bool(m))
        need(x['rank_buffer']==(alloc[before][0]['origin']+36*4080 if before else 0))
        x['combined']=x['parent']+x['child']
        for k in summary:summary[k].append(x[k])
        for k in peaks:peaks[k]=max(peaks[k],x[k])
        if not m:
            need(x['ordinary']==x['installed']==base and x['details']==[] and
                 x['layout'] is None and x['available']==0)
            continue
        ref,expected,index=alloc[m]
        need(x['layout']==index and x['available']==ref['spare'] and
             x['ordinary']==ref['ordinary'] and len(x['details'])==144)
        for r,(size,bits,origin,received,h) in zip(x['details'],expected,strict=True):
            need(all(fixed(y) for y in r.values()) and 0<=r['header']<=h*133*8 and
                 0<=r['header']<=r['moves']<=8*(origin+received+h*133)<=size and
                 (r['cast'],r['nbits'],r['origin'],r['received'])==(size,bits,origin,received))
            need(r['max_step'] in (0,1) and (r['moves']>0)==bool(r['max_step']) and
                 r['error']+1.e-17>=r['ordinary_error'] and r['peak']**2<=r['squared']+1.e-17)
        k=stable([x['installed'],x['details']])
        need(k==seen.setdefault(m,k))
        s={f:sum(r[f] for r in x['details']) for f in ('cast','moves','header','origin',
                          'received','squared','error','ordinary_error')}
        s['body']=s['moves']-s['header']
        s['max_difference']=max(r['peak'] for r in x['details'])
        need(s['cast']==644087808 and s['origin']==ref['origin'] and
             s['received']==end['length'] and 0<s['moves']<s['cast'] and s['squared']>0)
        table[m]=s
    need(len(seen)==15 and len(set(seen.values()))==15)
    return table,dict(peak=peaks,timings={k:distribution(q) for k,q in summary.items()})


def grade():
    inv,end,g=defined()
    alloc={k:allocation(k,inv['length']) for k in range(1,16)}
    reports=[assess(a,inv,end,alloc) for a in range(1,4)]
    cpu=sum(v['timings']['total_s']['total'] for _,v in reports)
    need(cpu+end['library_s']+end['acquire_s']<=end['total_s']+.0001)
    names=['joint','product','parity']
    rows=[]
    for m in range(1,16):
        u,v,w=[q[m] for q,_ in reports]
        need(u['ordinary_error']==v['ordinary_error']==w['ordinary_error'])
        rows.append(dict(mask=m,joint=u,product=v,parity=w,
                  saved_product=v['moves']-u['moves'],saved_parity=w['moves']-u['moves'],
                  fewer=u['moves']+10**6<=min(v['moves'],w['moves']),
                  fidelity=all(u[k]<=min(v[k],w[k]) for k in ['squared','error'])))
    return dict(pass_paths=True,pass_message=all(r['fewer'] for r in rows),
        pass_fidelity=all(r['fidelity'] for r in rows),convention_test=g['pass_single'],
        systems={name:v for name,(_,v) in zip(names,reports,strict=True)},rows=rows)


if __name__=='__main__':print(json.dumps(grade(),sort_keys=True,indent=2,allow_nan=False))
