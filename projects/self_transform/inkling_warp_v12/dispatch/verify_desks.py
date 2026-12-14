"""Independent decoding, exact job scoring and optional source-backed refit."""
from pathlib import Path
from collections import Counter,defaultdict
import json,math,hashlib,re,sys,struct

def check(x,msg):
    if not x:raise ValueError(msg)

def read(f):return json.loads(Path(f).read_bytes())
def sha(x):return hashlib.sha256(x).hexdigest()

def desk(code):
    if 32<=code<58:return chr(code+33)
    if 15<=code<21:return str(code-15)
    raise ValueError('unknown desk')

def audit(base=None):
    p=read('desk-layout.json')
    fit=p['panel']['fit']
    dev=p['panel']['dev']
    check(len(fit)==256 and len(dev)==128 and len(p['labels'])==len(set(p['labels']))==32,'shapes')
    seen=set()
    paired=set()
    for items in (fit,dev):
        pair=set()
        for row in items:
            a,b=row['labels']
            check(a!=b and (a,b) not in paired and (a,b) not in pair and (b,a) not in paired,'order')
            pair.add((a,b))
            for col in row['words']:
                check(len(col)==64 and col not in seen,'repeated request')
                seen.add(col)
        paired.update(pair)
        check(all(Counter(row['labels'][i] for row in items)==Counter({j:len(items)//32 for j in range(32)})
                  for i in (0,1)),'balance')
    results={}
    for name in ['lexical','words']:
        data=read(name+'.json')
        compact=name=='words'
        codes=data['instructions' if compact else 'outputs']
        ok=[]
        singles=[0,0]
        for row,(a,sep,b,end) in zip(dev,codes,strict=True):
            check((sep,end)==(198,200010),'framing')
            text=desk(a)+'\n'+desk(b)
            out=[p['alphabet'].index(c) for c in text.splitlines()]
            for j in (0,1):singles[j]+=int(out[j]==row['labels'][j])
            ok.append(out==row['labels'])
        score=data if compact else data['stats']
        check(sum(ok)==score['jobs'] and sum(singles)==score['components'],'outcomes')
        if not compact:check(score['rejected'] and sum(ok)>=64,'veto')
        results[name]=dict(jobs=sum(ok),slots=singles,bytes=data['bytes'] if compact else sum(data['payload'].values()),
                           rejected=sum(ok)>=64)
    blob=Path('words.bin').read_bytes()
    check(sha(blob)==data['sha'] and len(blob)==data['bytes']<16384 and
          sha(blob[:-32])==blob[-32:].hex() and blob[:4]==b'DK12','encoding')
    n,examples,nl,eos=struct.unpack_from('<HHII',blob,4)
    check(n==data['terms'] and examples==512 and nl==198 and eos==200010 and
          blob[16:48].decode()==p['alphabet'],'words')
    index=48
    lex={}
    for _ in range(n):
        a,b=blob[index:index+2]
        name=blob[index+2:index+2+a].decode()
        index+=a+2
        counts=blob[index:index+2*b]
        q=dict(zip(counts[::2],counts[1::2]))
        check(len(q)==b and name not in lex and all(i<32 and 0<z<=16 for i,z in q.items()),'posting')
        lex[name]=q
        index+=2*b
    check(index==len(blob)-32,'end')
    if base:
        check(sha(Path(base).read_bytes())==p['sources']['train'],'source')
        source=read(base)
        def terms(j):
            return sorted({q for q in re.split(r'[^a-z0-9]',source[j][0].lower()) if q})
        raw=defaultdict(Counter)
        for row in fit:
            for idx in row['source']:
                label=p['labels'].index(source[idx][1])
                for word in terms(idx):raw[word][label]+=1
        check(raw==lex,'independent dictionary')
        for row,answer in zip(dev,data['instructions'],strict=True):
            for idx,target in zip(row['source'],answer[::2],strict=True):
                totals=[sum(math.log(1+raw[s][k])*math.log(513/(1+sum(raw[s].values())))**2
                          for s in terms(idx)) for k in range(32)]
                check(p['alphabet'][totals.index(max(totals))]==desk(target),'word replay')
    print(json.dumps(results,indent=1,sort_keys=True))

if __name__=='__main__':audit(*sys.argv[1:])
