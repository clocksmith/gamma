import os
from pathlib import Path
OUTPUT = Path(os.environ.get('SIXBIT_OUTPUT', '.')).resolve()
OUTPUT.mkdir(exist_ok=True, parents=True)
LITERALS = Path(__file__).resolve().parents[3]
"""Serialize the two selected historical WGSL successes, with exact decode checks."""
import sys, json, math, struct, subprocess, hashlib, io
from pathlib import Path
root=LITERALS; out=OUTPUT
sys.path.insert(0,str(root/'capacity-bakeoff-v1'))
import bakeoff as b
inputs=(root/'capacity-race-v1/boundary-instances.json').read_bytes()
rows=json.loads(inputs)['corpora']
result={'input_sha256':hashlib.sha256(inputs).hexdigest(),'rows':{}}

def encode(programs,vocab,bits,escape):
    vocab=[s.encode() for s in vocab]
    idx={t:i for i,t in enumerate(vocab)}
    assert len(vocab)+escape <= 1<<bits and len(vocab)==len(idx)
    raw=b'SB01'+bytes([bits,escape])+struct.pack('>HH',len(vocab),len(programs))
    raw+=b''.join(bytes([len(t)])+t for t in vocab)
    payload=[]; lengths=[]; counts=[]
    for s in programs:
        ops,nb,_,_=b.optimal_parse_dp(s,[x.decode() for x in vocab],bits,allow_escape=escape)
        codes=[]
        for kind,t in ops:
            t=t.encode()
            if kind=='tok': codes.append(f'{idx[t]:0{bits}b}')
            else:
                codes.extend(f'{(1<<bits)-1:0{bits}b}'+f'{c:08b}' for c in t)
        payload.append(''.join(codes)); lengths.append(len(payload[-1])); counts.append(len(ops))
        assert len(payload[-1])==nb
    bitstr=''.join(payload); bitstr+='0'*((-len(bitstr))%8)
    return raw+struct.pack('>'+str(len(lengths))+'I',*lengths)+bytes(int(bitstr[i:i+8],2) for i in range(0,len(bitstr),8)),sum(counts)

def decode(raw):
    f=io.BytesIO(raw); assert f.read(4)==b'SB01'
    bits,escape,n,k=struct.unpack('>BBHH',f.read(6))
    vocab=[f.read(f.read(1)[0]) for _ in range(n)]
    widths=struct.unpack('>'+str(k)+'I',f.read(4*k))
    stream=''.join(f'{c:08b}' for c in f.read())
    p=0; out=[]
    for width in widths:
        end=p+width
        dest=bytearray()
        while p<end:
            code=int(stream[p:p+bits],2); p+=bits
            if escape and code==(1<<bits)-1:
                dest.append(int(stream[p:p+8],2));p+=8
            else: dest.extend(vocab[code])
        assert p==end
        out.append(bytes(dest))
    assert set(stream[p:])<= {'0'}
    return out

for name in ('B04','B11'):
    progs=rows[name]['programs']
    diag=b.diagnose_full_corpus(progs,k=2,budget=64,max_bytes=160,measure_memory=False)
    assert diag['status']=='FEASIBLE'
    seed=diag['construction']['dictionary']
    cands=b.candidate_w2_fragments(progs,max_bytes=160,limit=400)
    alpha=sorted(set(''.join(progs)))
    row={'files':len(progs),'alphabet':len(alpha),'seed':len(seed),'raw_bytes':sum(len(p.encode()) for p in progs)}
    for label,v,bits,esc in (
      ('bits_no_escape',b.fill_dictionary_slots(progs,seed,64,6,False,cands),6,False),
      ('six_escape',b.build_6bit_escape_vocab(progs,cands),6,True),
      ('seven_bit',b.fill_dictionary_slots(progs,alpha,128,7,False,cands),7,False),
    ):
        raw,count=encode(progs,v,bits,esc)
        assert decode(raw)==[p.encode() for p in progs]
        (out/(name+'-'+label+'.bin')).write_bytes(raw)
        row[label]={'archive_bytes':len(raw),'entries':len(v),'operations':count}
    packed=b''.join(struct.pack('>I',len(p.encode()))+p.encode() for p in progs)
    z=subprocess.run(['zstd','-q','-19','-c'],input=packed,check=True,capture_output=True).stdout
    assert subprocess.run(['zstd','-q','-d','-c'],input=z,check=True,capture_output=True).stdout==packed
    (out/(name+'.zst')).write_bytes(z)
    row['zstd19_aggregate']={'archive_bytes':len(z)}
    result['rows'][name]=row
    print(name,row,flush=True)
(out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
