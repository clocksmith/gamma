"""Second implementation. Check the arithmetic alone, or rebuild data and all moments."""
import hashlib, json, os, struct, sys
from pathlib import Path
import numpy as np

def h(b):
    return hashlib.sha256(b).hexdigest()

def expect(x,msg):
    if not x:
        raise ValueError(msg)

def layer(directory):
    manifest=(directory/'manifest.json').read_bytes()
    expect(h(manifest)=='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17','model pin')
    doc=json.loads(manifest)
    def read(idx,base,count):
        with open(directory/doc['shards'][idx]['filename'],'rb') as f:
            f.seek(base)
            chunk=f.read(count)
        expect(len(chunk)==count,'truncated tensor')
        return chunk
    current=doc['tensors']['model.layers.23.self_attn.o_proj.linear.weight']
    buf=read(current['shard'],current['offset'],current['size'])
    words=np.frombuffer(buf,'<u2')
    # Assemble a table from all 65,536 BF16 encodings, with binary16 rounding.
    with np.errstate(over='ignore',invalid='ignore'):
        table=np.arange(65536,dtype='<u4')
        half=(table*65536).view('<f4').astype('<f2')
    y=half[words].reshape(2304,3072)
    expect(h(y)=='51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8','deployed projection')
    units=(y.astype('f8')*16777216).astype('i8')
    peak=np.abs(units).max(1)
    # Exact rational division including half ties toward +infinity.
    q=((32768*units+peak[:,None])//(2*peak[:,None])).astype('<i2')
    scales=(peak/2**38).astype('<f4')
    digest=h(q.tobytes()+scales.tobytes())
    expect(digest=='54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752','canonical Q16')
    expect(int(peak.min())>0 and int(np.max(np.abs(q)))==16384,'canonical range')
    base=sum(int(s)**2*int(row@row) for s,row in zip(peak,q.astype('i8'),strict=True))
    spans=doc['tensors']['lm_head.weight']['spans']
    def row(idx):
        offset=4608*idx
        for piece in spans:
            if offset<piece['size']:
                expect(offset+4608<=piece['size'],'split head row')
                raw=read(piece['shardIndex'],piece['offset']+offset,4608)
                return half[np.frombuffer(raw,'<u2')].tobytes()
            offset-=piece['size']
        raise ValueError('bad head index')
    data=row(146946)+row(145914)
    nums=struct.unpack('<4608e',data)
    delta=[int((a-b)*2**24) for a,b in zip(nums[:2304],nums[2304:],strict=True)]
    rms=sum(d*d for d in delta)
    def nearest(x):
        # Choose from the bounded grid, using exact midpoint comparisons.
        left,right=0,769
        while left+1<right:
            mid=(left+right)//2
            if (2*mid-1)**2*rms<=(1536*x)**2:
                left=mid
            else:
                right=mid
        return left if x>=0 else -left
    u=[nearest(a) for a in delta]
    common=dict(q16=digest,head=h(data),step=h(struct.pack('<2304h',*u)),frobenius_squared=base,
                four_rounding=3072*sum(v*v for v in peak.tolist()))
    return common,q,[int(p)*v for p,v in zip(peak,u,strict=True)]

def column_rank(a):
    # Binary column elimination, pivot on the first nonzero row.
    transformed=a!=a[:,0:1]
    transformed[:,0]=True
    span={}
    for v in np.packbits(transformed.T,axis=1):
        z=int.from_bytes(v,'big')
        while z:
            low=z&-z
            if low not in span:
                span[low]=z
                break
            z^=span[low]
    return len(span)

def gram(mask,d):
    # Use incidence counts, not signed Hamming distances. Every entry in
    # G before scaling is an integer of magnitude below 2**24.
    a=mask.astype('f8')
    sums=a.sum(1)
    g=4*(a.shape[1]*(a@a.T)-np.outer(sums,sums))
    expect(np.all(g==g.astype('i8')),'nonintegral counts')
    trace=square=0
    rows=[x*x for x in d]
    for i,row in enumerate(g.astype('i8')):
        trace+=rows[i]*int(row[i])
        square+=rows[i]*sum(v*v*y for v,y in zip(row.tolist(),rows,strict=True))
    return trace,square

def masks(q):
    yield 'coupling',np.logical_or(q[:,1::2]>=4096,q[:,1::2]<=-4096)
    yield 'translation',np.zeros((2304,1536),bool)
    src=b''.join(hashlib.shake_256(b'CS01/placebo'+bytes.fromhex('bb2f8175d4a62c9e')+
                i.to_bytes(4,'little')).digest(196608)[::2] for i in range(0,2304,64))
    yield 'placebo',np.frombuffer(src,'u1').reshape(2304,1536)<=31

def rebuild(directory,record):
    common,q,disp=layer(directory)
    for key,value in common.items():
        expect(record[key]==value,key)
    active=[i for i,x in enumerate(disp) if x]
    magnitudes=[disp[i] for i in active]
    for name,m in masks(q):
        a=m[active]
        tr,ss=gram(a,magnitudes)
        check=dict(fingerprint=h(np.packbits(a,axis=1,bitorder='little')),rows=len(active),
                   cols=1536,negative=int(np.sum(a)),binary_rank=column_rank(a),
                   trace=tr,square_sum=ss,energy=3072*sum(x*x for x in disp))
        for key,v in check.items():
            expect(record['arms'][name][key]==v,(name,key))
    return common

def arithmetic(record):
    den=10**12
    initial=record['frobenius_squared']
    arms=record['arms']
    expect(record['programs']==2**3072 and record['fixed']==den and initial>0,'global')
    expect(set(arms)=={'placebo','translation','coupling'},'programs')
    expect(len({(a['energy'],a['rows']) for a in arms.values()})==1,'movement or row mismatch')
    expect(arms['translation']['binary_rank']==1 and arms['translation']['trace']==0,'translation')
    for kind,a in arms.items():
        m,n=a['rows'],a['cols']
        t,v,total=a['trace'],a['square_sum'],a['energy']
        expect(0<m<=2304 and n==1536 and 0<=a['negative']<=m*n,'dimensions')
        expect(1<=a['binary_rank']<=min(m,n) and 0<=2*t<=total*n,'rank or projection')
        expect(0<=v<=t*t<=v*min(n-1,m),'moment inequality')
        expect(set(a['limits'])=={'1','4','8','16','64'},'ranks')
        for label,values in a['limits'].items():
            rank=int(label)
            lo=values['exact_floor']
            ep=values['conversion_ceiling']
            actual=values['fp32_floor']
            if t*t>rank*v:
                def fits(x):
                    # Equivalent to the unrounded lower bound being >= x / den,
                    # after subtracting the ceiling of the square root.
                    used=(x*x*n*total+den**2-1)//den**2
                    return used<=t and (t-used)**2>=rank*v
                expect(lo>=0 and fits(lo) and not fits(lo+1),'distance floor')
            else:
                expect(lo==0,'clamped floor')
            def safe(x):
                y=x*2**24-den
                return y>=0 and y*y*total>=4*initial*den**2
            expect(safe(ep) and not safe(ep-1),'rounding')
            num=den*max(0,lo-ep)
            expect(actual*(den+ep)<=num<(actual+1)*(den+ep),'FP32 floor')
        penalty=a['rounding_ceiling']
        right=record['four_rounding']*den**2
        expect(0<penalty and 4*total*(penalty-1)**2<right<=4*total*penalty**2,'rounding penalty')
        expect(a['rounded4_floor']==max(0,a['limits']['4']['exact_floor']-penalty),'rounded bound')
        passed=a['binary_rank']>512 and a['limits']['4']['exact_floor']>=den//10
        expect(a['passed'] is passed,'prospective gate')
    return {k:a['passed'] for k,a in arms.items()}

if __name__=='__main__':
    rec=json.loads(Path(sys.argv[1]).read_text())
    flags=arithmetic(rec)
    if len(sys.argv)==3 and sys.argv[2]=='--rebuild':
        print(json.dumps(dict(data=rebuild(Path(os.environ['MODEL']),rec),checked=flags),indent=2))
    else:
        expect(len(sys.argv)==2,'unexpected argument')
        print('Summary arithmetic only. Weights and moments require --rebuild.',flags)
