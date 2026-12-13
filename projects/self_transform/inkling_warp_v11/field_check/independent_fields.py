"""Decode WH01 by explicit bit parity and I801 by four separate integer products."""
import hashlib, json, math, os, struct, sys
from pathlib import Path
import numpy as np

ROWS, COLS, GRID = 2304, 3072, 4096
SITES = (17,23)
GROUPS = ('solo-S2','binding-S2','solo-S4','binding-S4','binding-S1')
Q16 = ('cee4f01dbf7c62633aa26a1784b45be273148e83dad9cb7e40e18bd04c5c537f',
       '54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752')
HALF = ('97a41bc4f38e33dcdfaee7315ff22a027e017d9809624f4b73f09f100be054c3',
        '51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8')
SEED = 0x4bde51c39112d787
PREFIX = b'Inkling v11 Q16 row code add\0'+bytes.fromhex(''.join(Q16))

def sha(*bufs):
    m=hashlib.sha256()
    for buf in bufs:m.update(buf)
    return m.hexdigest()

def check(condition,detail):
    if not condition: raise ValueError(detail)

def file_codes(directory,index):
    raw=(directory/'manifest.json').read_bytes()
    check(sha(raw)=='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17','manifest')
    info=json.loads(raw)
    key=f'model.layers.{SITES[index]}.self_attn.o_proj.linear.weight'
    wanted=info['tensors'][key]
    check(wanted['shape']==[ROWS,COLS] and wanted['dtype']=='BF16','type or shape')
    data=bytearray()
    for segment in wanted.get('spans',[wanted]):
        shard=info['shards'][segment.get('shardIndex',segment.get('shard'))]['filename']
        with open(directory/shard,'rb') as f:
            f.seek(segment['offset'])
            part=f.read(segment['size'])
            check(len(part)==segment['size'],'short tensor read')
            data.extend(part)
    check(len(data)==2*ROWS*COLS,'projection length')
    numbers=np.frombuffer(data,'<u2').astype('<u4') << 16
    half=numbers.view('<f4').astype('<f2')
    check(sha(half)==HALF[index],'binary16')
    a=half.astype('<f4').reshape(ROWS,COLS)
    scale=np.ldexp(np.amax(abs(a),axis=1,keepdims=True),-14)
    check((scale>0).all() and np.isfinite(scale).all(),'row scale')
    code=np.floor(a/scale+np.float32(.5)).astype('<i2')
    check(sha(code,scale)==Q16[index],'starting lattice')
    return code,scale

def round_divide(x,d):
    # Python and NumPy floor division. For x < 0 subtract one unit from the
    # rounding bias, so a negative exact half rounds away from zero too.
    return (x+(d//2)-(x<0))//d

def direct_table(frequencies,values):
    # Explicit inner products on binary coordinates, no butterfly updates.
    parity=np.array([1 if i.bit_count()%2==0 else -1 for i in range(GRID)],np.int32)
    i=np.arange(GRID,dtype=np.int32)
    table=np.zeros(GRID,dtype=np.int32)
    for f,a in zip(frequencies,values,strict=True):
        table+=int(a)*parity[i & int(f)]
    return round_divide(table,64)

def walsh(idx,coefficients):
    stream=hashlib.shake_256(b'WH01'+SEED.to_bytes(8,'little')+bytes([SITES[idx]])).digest(24*GRID+ROWS+COLS)
    order=[]
    for start in (0,8*GRID,16*GRID):
        seq=struct.unpack_from('<4096q',stream,start)
        order.append(np.array(sorted(range(GRID),key=seq.__getitem__),np.int32))
    signs=np.array([1 if b%2 else -1 for b in stream[24*GRID:]],np.int32)
    table=direct_table(order[2][:len(coefficients)],coefficients)
    def read(a,b):
        v=table[order[0][a:b,None] ^ order[1][None,:COLS]]
        return v * signs[a:b,None]*signs[None,ROWS:]
    return read

def rounded(x):
    return np.copysign(np.floor(abs(x)+.5),x)

def requantize(params,scale,idx):
    check(len(params)==172032,'source adapter size')
    def byte_rows(x):
        mx=abs(x).max(axis=1,keepdims=True)/127
        y=rounded(x/np.where(mx==0,1,mx))
        check(np.isfinite(y).all() and abs(y).max()<=127,'adapter factor')
        return y.astype('i1'),mx.ravel()
    flat=np.frombuffer(params,'<f4').reshape(2,-1)[idx].astype('f8')
    right,sr=byte_rows(flat[:4*COLS].reshape(4,COLS))
    left,sl=byte_rows((flat[4*COLS:].reshape(ROWS,4)/scale).T)
    integers=rounded(np.ldexp(sl*sr,22))
    check(integers.min()>=0 and integers.max()<2**31,'factor scale')
    return integers.astype('<i4').tobytes()+left.T.tobytes()+right.tobytes()

def packet(blob,index,params=None,scale=None):
    check(index in (0,1) and len(blob) in (512,1024,2048,43104),'size')
    check(sha(PREFIX,blob[:-32])==blob[-32:].hex(),'packet seal')
    tag,v,bits,s0,s1,h,w,n,count,seed,total=struct.unpack('<4sBBBBHHHHQQ',blob[:32])
    check((v,s0,s1,h,w,n,total)==(1,17,23,ROWS,COLS,GRID,len(blob)-64),'layout')
    c=blob[32+index*total//2:32+(index+1)*total//2]
    if tag==b'WH01':
        check(total in (448,960,1984) and bits==6 and seed==SEED and count*4==total and params is None,'WH01')
        return walsh(index,np.frombuffer(c,'<i2'))
    check((tag,count,bits,seed,total)==(b'I801',4,22,0,43040),'I801')
    check(params is not None and c==requantize(params,scale,index),'inconsistent signed factors')
    mult=np.frombuffer(c,'<i4',4).astype(np.int64)
    u=np.frombuffer(c,'i1',4*ROWS,16).reshape(ROWS,4).astype(np.int64)
    v=np.frombuffer(c,'i1',4*COLS,16+4*ROWS).reshape(4,COLS).astype(np.int64)
    def read(a,b):
        q=np.zeros((b-a,COLS),np.int64)
        for k in range(4):
            q+=np.multiply.outer(u[a:b,k],v[k])*mult[k]
        return round_divide(q,2**22)
    return read

def materialize(code,scales,ops):
    stored,view=hashlib.sha256(),hashlib.sha256()
    old,new,changed,low,high=0.,0.,0,32767,-32768
    # Different tile width than the live engine. No in-place writes here.
    for start in range(0,len(code),97):
        end=min(len(code),start+97)
        x=code[start:end].astype(np.int64)
        s=scales[start:end]
        d=np.zeros_like(x)
        for f in ops:d+=f(start,end)
        y=x+d
        low=min(low,int(y.min()))
        high=max(high,int(y.max()))
        check(low>=-32768 and high<=32767,'integer storage overflow')
        changed+=np.count_nonzero(d)
        old+=float(np.square(x*s).sum(dtype=np.float64))
        new+=float(np.square(d*s).sum(dtype=np.float64))
        stored.update(y.astype('<i2'))
        view.update(y.astype('<f4')*s)
    stored.update(scales)
    return dict(codes=stored.hexdigest(),compute=view.hexdigest(),changed=int(changed),
                minimum=low,maximum=high,relative=math.sqrt(new/old))

def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]

def one(rows,kind):
    result,=[r for r in rows if r['event']==kind]
    return result

def verify(state,record,i):
    for k in ('codes','compute'):check(state[k]==record[k][i],(k,SITES[i]))

def run(path,controls,model):
    summary={}
    for i in (0,1):
        site=SITES[i]
        q,s=file_codes(model,i)
        source=materialize(q,s,[])
        check(source['codes']==Q16[i],'independent base')
        fields={}
        first={}
        for size in (512,1024,2048):
            for g in GROUPS:
                name=f'{g}-{size}'
                log=lines(path/(name+'.trace.jsonl'))
                ready=one(log,'ready')
                verify(source,dict(codes=ready['codes'],compute=ready['view_sha']),i)
                test=[r for r in log if r['event']=='tested']
                arms=[f'walsh{size}']
                if size==512:arms+=['int8_svd','int8_plain']
                check([r['arm'] for r in test]==arms,'missing or reordered programs')
                for row in test:
                    arm=row['arm']
                    data=(path/name/(arm+'.bin')).read_bytes()
                    check(sha(data)==row['sha'] and len(data)==row['bytes'],'program digest')
                    raw=None
                    if arm.startswith('int8_'):
                        label=arm[5:]+'_lora'
                        source_dir=controls/g
                        raw=(source_dir/(label+'.f32')).read_bytes()
                        seal=json.loads((source_dir/'locked.json').read_text())[label]
                        check(sha(raw)==seal,'reference digest')
                    else:
                        check(len(data)==size and data[:4]==b'WH01','Walsh length')
                    read=packet(data,i,raw,s)
                    calculated=materialize(q,s,[read])
                    verify(calculated,row['install'],i)
                    verify(source,row['inverse'],i)
                    diagnostics=row['displacement'][str(site)]
                    check(calculated['changed']==diagnostics['changed'],'count')
                    check(abs(diagnostics['relative']-calculated['relative'])<=1e-10,'relative norm')
                    fields[g+'/'+arm]=calculated
                    if arm=='walsh512' and g in GROUPS[:3]:
                        first[GROUPS.index(g)+1]=read
        check(len(fields)==25 and len(first)==3,'incomplete')
        stack=lines(path/'stack.trace.jsonl')
        steps=[r for r in stack if r['event']=='transition']
        active=set()
        visit=[]
        for event,op in zip(steps,(1,2,3,-1,-2,-3,3,2,1,-3,-2,-1),strict=True):
            check(event['op']==op,'transition order')
            if op>0:active.add(op)
            else:active.remove(-op)
            ids=sorted(active)
            code=''.join(map(str,ids)) or 'base'
            check(event['active']==code,'state label')
            # Reconstruct each from the starting file and net active set.
            state=materialize(q,s,[first[j] for j in ids])
            verify(state,event,i)
            visit.append(dict(active=code,**state))
        check(len(visit)==12 and len(set(row['codes'] for row in visit))==6,'stack')
        summary[str(site)]=dict(initial=source,edits=fields,stack=visit)
    return summary

if __name__=='__main__':
    check(sys.byteorder=='little','little-endian required')
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),Path(os.environ['MODEL'])),indent=2,allow_nan=False))
