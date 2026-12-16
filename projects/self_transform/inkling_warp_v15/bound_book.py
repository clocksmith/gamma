"""One executable payload containing the entire retrieval book and exact int8 edit."""
from pathlib import Path
import json
from hashlib import sha256
import struct
import sys
import zlib
import torch as t
from desks import SYS,USER,MODEL,END,DESKS,HEAD,TAIL,index,key
from desk_serve import load
from call_language import Language
from pair_order import request
from programs import SHARING,packet,unpack
from mask import check,sha
from common import raw

HEADER=struct.Struct('<4sIHH')
N=12032
G=288
SEED=151935
EDIT='e48ab1b8d12c6d747644170aa8424653b5ebfc74372774e9aac2946e97b04aac'


def initial(seed):
    rng=t.Generator().manual_seed(seed)
    x=t.cat([(32*t.randn(n,generator=rng)).round().clamp(-127,127).to(t.int8)
             for shape in SHARING['attention'][0] for n in shape])
    check(len(x)==N,'initializer')
    return x


def encode(tok,tasks,weights):
    check(sha(weights)==EDIT and len(weights)==N+G+40,'selection')
    lang=Language(tok,tasks)
    all_rows=[]
    for d,s in DESKS.items():
        book={a:[] for a in s.split()}
        for j,r in enumerate(sorted(tasks[d]['fit'],key=lambda r:r['case'])):
            act,*fields=lang.text(r['goal'][:-1]).split('|')
            pairs=[q.split('=',1) for q in fields]
            book[act].append([request(lang,r),pairs,j])
        all_rows.append([d,list(book.items())])
    data=json.dumps([HEAD,TAIL,all_rows],separators=(',',':')).encode()
    text=zlib.compress(data,9)
    original=t.frombuffer(bytearray(weights[8:8+N]),dtype=t.int8)
    delta=zlib.compress(raw(original-initial(SEED)),9)
    msg=HEADER.pack(b'BND1',SEED,len(text),len(delta))+text+delta+weights[-32-G:]
    check(len(msg)+32<=16384,'budget')
    return msg+sha256(msg).digest()


def expand(tok,blob):
    magic,seed,a,b=HEADER.unpack_from(blob)
    j=HEADER.size
    check(magic==b'BND1' and len(blob)==j+a+b+G+64<=16384 and
          sha256(blob[:-32]).digest()==blob[-32:],'corrupt program')
    text=zlib.decompress(blob[j:j+a])
    head,tail,groups=json.loads(text)
    delta=zlib.decompress(blob[j+a:j+a+b])
    check(len(delta)==N,'length')
    x=initial(seed)+t.frombuffer(bytearray(delta),dtype=t.int8)
    weights=packet('attention',bytes(raw(x))+blob[-G-64:-64],3)
    check(weights[-32:]==blob[-64:-32] and sha(weights)==EDIT,'recovery')
    enc=lambda s:tok.encode(s,add_special_tokens=False).ids
    tables={}
    catalog={}
    for d,actions in groups:
        check(' '.join(a for a,_ in actions)==DESKS[d],'desk')
        rows=[]
        fields=set()
        for act,data in actions:
            check(len(data)==6,'examples')
            for q,args,position in data:
                target=act+''.join('|'+k+'='+v for k,v in args)
                fields.update(k for k,_ in args)
                rows.append(dict(text=q,case=position,target=target))
        check(sorted(r['case'] for r in rows)==list(range(len(rows))),'tie order')
        catalog[d]={'fit':[dict(goal=enc(r['target']+END)) for r in rows]}
        prompt=SYS+head+' Actions: '+', '.join(sorted(a for a,_ in actions))+'. Example fields: '+', '.join(sorted(fields))+'.'+tail
        tables[d]=prompt,index(rows)
    check(set(catalog)==set(DESKS),'coverage')
    return Language(tok,catalog),tables,unpack(weights,'attention',3)


def requests(lang,tables,d,rows):
    prompt,rank=tables[d]
    def ask(q):return USER+q+END+MODEL
    result=[]
    for r in rows:
        text=request(lang,r)
        examples=rank(dict(text=text))[:4]
        words=prompt+''.join(ask(x['text'])+x['target']+END for x in examples)
        result.append(dict(case=r['case'],ids=list(lang.tokens(words+ask(text)))))
    return result


def checkall(tok,tasks,blob):
    lang,tables,q=expand(tok,blob)
    check(lang.schema==Language(tok,tasks).schema,'labels')
    for d in DESKS:
        for which in ('val','dev'):
            g=tasks[d][which]
            r=requests(lang,tables,d,g['catalog'])
            check([e['ids'] for e in r]==[e['ids'] for e in g['near']],'retrieval')
    print(len(blob),sha(blob),HEADER.unpack_from(blob),sha(lang.schema))


if __name__=='__main__':
    from tokenizers import Tokenizer
    from desks import TOKEN
    tk,source,weights,path=map(Path,sys.argv[1:])
    check(sha(tk.read_bytes())==TOKEN,'tokenizer')
    tok=Tokenizer.from_file(str(tk))
    tasks=load(source)
    b=encode(tok,tasks,weights.read_bytes())
    checkall(tok,tasks,b)
    with path.open('xb') as out:out.write(b)
