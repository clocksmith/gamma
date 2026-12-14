"""One deterministic tokenizer-free scoring dictionary. No external fitted information."""
import sys,pathlib,collections,re,math,json,struct,time,hashlib
from two_desks import load,need,ALPHABET,NL,EOS
from outside_desks import check,targets,render
from pathlib import Path

def sha(x):return hashlib.sha256(x).digest()
def words(x):return sorted(set(re.findall('[a-z0-9]+',x.lower())))

def pack(x,y):
    v=collections.defaultdict(collections.Counter)
    for t,j in zip(x,y,strict=True):
        for s in words(t):v[s][j]+=1
    header=struct.pack('<4sHHII',b'DK12',len(v),len(x),NL,EOS)+ALPHABET.encode()
    out=bytearray(header)
    for s in sorted(v):
        out.extend(bytes([len(s),len(v[s])])+s.encode())
        for j,n in sorted(v[s].items()):out.extend(bytes([j,n]))
    return bytes(out)+sha(out)


def decode(blob):
    need(80<=len(blob)<=16384 and sha(blob[:-32])==blob[-32:],'checksum')
    magic,n,size,nl,eos=struct.unpack_from('<4sHHII',blob)
    need(magic==b'DK12' and size==512 and nl==198 and eos==200010,'shape')
    alphabet=blob[16:48].decode()
    need(len(set(alphabet))==len(alphabet)==32,'letters')
    i=48
    terms={}
    for _ in range(n):
        a,b=blob[i:i+2]
        w=blob[i+2:i+2+a].decode('ascii')
        need(a>0 and words(w)==[w] and w not in terms and 1<=b<=32,'word')
        i+=2+a
        d={blob[j]:blob[j+1] for j in range(i,i+2*b,2)}
        need(len(d)==b and all(j<32 and 1<=v<=16 for j,v in d.items()),'frequency')
        i+=2*b
        z=math.log((1+size)/(1+sum(d.values())))**2
        terms[w]=tuple((k,z*math.log(1+c)) for k,c in d.items())
    need(i==len(blob)-32,'trailing data')
    return alphabet,terms


def call(compiled,pair):
    alphabet,terms=compiled
    pieces=[]
    for text in pair:
        v=[0.]*32
        for s in words(text):
            for j,a in terms.get(s,()):v[j]+=a
        pieces.append(alphabet[v.index(max(v))])
    return '\n'.join(pieces)


def main():
    src=load(sys.argv[1])
    meta=json.loads(Path(sys.argv[2]).read_bytes())
    need(check(src,meta),'layout')
    x,y=targets(src,meta,'fit')
    requests,gold=targets(src,meta,'dev')
    begin=time.perf_counter()
    blob=pack(x,y)
    stored=Path(sys.argv[3])
    stored.write_bytes(blob)
    compiled=decode(stored.read_bytes())
    elapsed=time.perf_counter()-begin
    begin=time.perf_counter()
    pred=[call(compiled,requests[j:j+2]) for j in range(0,len(requests),2)]
    time_s=time.perf_counter()-begin
    encoded=[render([ALPHABET.index(x) for x in p.split('\n')]) for p in pred]
    truth=[render(gold[j:j+2]) for j in range(0,len(gold),2)]
    print(json.dumps(dict(seconds=time_s,prep_s=elapsed,sha=sha(blob).hex(),bytes=len(blob),terms=len(compiled[1]),
        instructions=encoded,components=sum((x==a)+(y==b) for (x,_,y,_),(a,_,b,_) in zip(encoded,truth)),
        jobs=sum(p==q for p,q in zip(encoded,truth))),sort_keys=True,indent=1))

if __name__=='__main__':main()
