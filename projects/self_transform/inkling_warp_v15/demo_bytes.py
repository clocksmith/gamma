"""Lossless ordinary rival. Preserve the four messages and their exact processing order."""
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import struct
import sys
import time
import zlib

ORDERS=list(permutations(range(4)))
GPU='f673522ca938ce1e6283c6f20d96d7f56fe0009f25e97adf10e8104178ba5666'
TOK='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
SOURCES={'train-prompts.json':'fd12155d1cad991b05d2e3584d1e2345c303d7839444c6ba37fe6d79f9050330',
         'train-answers.json':'9e9b8800ad4b47162c6cf1c70fb9868733214a8922755ae5ff51cc5d772ee534'}
USER='<|message_user|><|content_text|>'
MODEL='<|message_model|><|content_text|>'
END='<|end_message|>'
SYSTEM='<|message_system|><|content_text|>Thinking effort level: 0'+END


def digest(b):return sha256(b).hexdigest()


def encode(pp,aa):
    if len(pp)!=4 or len(aa)!=4 or any(not x or b'\x00' in x for x in pp+aa):
        raise ValueError('demonstrations')
    def candidates():
        for j,p in enumerate(ORDERS):
            questions=[pp[i] for i in p]
            for k,a in enumerate(ORDERS):
                replies=[aa[i] for i in a]
                for i,items in enumerate((questions+replies,replies+questions)):
                    data=b'\0'.join(items)
                    for level in (4,9):
                        c=zlib.compressobj(level,zlib.DEFLATED,-15,9)
                        raw=c.compress(data)+c.flush()
                        header=struct.pack('<4s4B',b'DM15',j,k,i,level)
                        yield len(raw),header+raw
    _,best=min(candidates())
    return best+sha256(best).digest()


def decode(b):
    if not 40<len(b)<65536 or sha256(b[:-32]).digest()!=b[-32:]:raise ValueError('identity')
    tag,q,r,i,l=struct.unpack_from('<4s4B',b)
    if tag!=b'DM15' or max(q,r)>=24 or i>1 or l not in (4,9):raise ValueError('version')
    c=zlib.decompressobj(-15)
    rows=c.decompress(b[8:-32],65536).split(b'\0')
    if c.unconsumed_tail or c.unused_data or not c.eof or len(rows)!=8 or not all(rows):raise ValueError('data')
    a,b=rows[:4],rows[4:]
    if i:a,b=b,a
    restore=lambda values,idx:[values[ORDERS[idx].index(k)] for k in range(4)]
    return restore(a,q),restore(b,r)


def main(folder,tokfile,inputs):
    from tokenizers import Tokenizer
    def checked(src,h):
        b=src.read_bytes()
        assert digest(b)==h
        return json.loads(b)
    train,answers=[checked(folder/n,h) for n,h in SOURCES.items()]
    pp=[r['prompt'].encode() for r in train[:4]]
    aa=[answers[r['id']].encode() for r in train[:4]]
    start=time.perf_counter()
    blob=encode(pp,aa)
    elapsed=time.perf_counter()-start
    prompts,replies=decode(blob)
    assert pp==prompts and aa==replies
    for j in range(len(blob)):
        changed=bytearray(blob)
        changed[j]^=1
        try:decode(changed)
        except ValueError:pass
        else:raise AssertionError('changed byte accepted')
    assert digest(tokfile.read_bytes())==TOK
    t=Tokenizer.from_file(str(tokfile))
    dev=checked(inputs,GPU)
    enc=lambda s:t.encode(s,add_special_tokens=False).ids
    demo=''.join(USER+p.decode()+END+MODEL+a.decode()+END for p,a in zip(prompts,replies,strict=True))
    prefix=enc(SYSTEM)
    typical=enc(SYSTEM+demo)
    assert prefix+enc(demo)==typical
    exact=[]
    for x,y in zip(dev['cases'],dev['examples'],strict=True):
        assert x['case']==y['case'] and x['ids'][:len(prefix)]==prefix
        rebuilt=typical+x['ids'][len(prefix):]
        assert rebuilt==y['ids']
        exact.append(digest(json.dumps(rebuilt,separators=(',',':')).encode()))
    assert len(set(exact))==16
    print(json.dumps(dict(sources=SOURCES,tokenizer=TOK,inputs=GPU,header=blob[:8].hex(),
        payload=digest(blob),bytes=len(blob),deflated=len(blob)-40,framed=len(demo.encode()),
        joined=sum(map(len,prompts+replies))+7,versions=[zlib.ZLIB_VERSION,zlib.ZLIB_RUNTIME_VERSION],
        extra=len(typical)-len(prefix),full=exact,decisions=24*24*2*2,rejected=len(blob)),sort_keys=True))
    print(f"offline packing {elapsed:.4f} s",file=sys.stderr)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
