"""Audit whether each open target is even a legal derivation. Grade only."""
from pathlib import Path
import json
import sys
from hashlib import sha256

from tokenizers import Tokenizer
from call_language import Language,END,MAX
from desk_serve import load
from desks import DESKS,key,JUDGE,TOKEN


def check(source,reference,tokenizer):
    tasks=load(source)
    ref=json.loads(reference.read_bytes())
    assert key(ref)==JUDGE and sha256(tokenizer.read_bytes()).hexdigest()==TOKEN
    meta={x['case']:x for x in ref['dev']}
    lang=Language(Tokenizer.from_file(str(tokenizer)),tasks)
    names={lang.text(seq) for seq in lang.labels}
    data=[]
    for d,g in tasks.items():
        for row in g['dev']['catalog']:
            case=row['case']
            r=meta[case]
            assert r['action'] in DESKS[d].split()
            body=r['goal']
            assert body[-1]==END and lang.text(body[:-1])==r['target'] and len(body)<=MAX
            assert 1<=len(r['args'])<=4
            valid=all(k in names for k,v in r['args'])
            # Replay the actual token stream, not a character-level approximation.
            for mode in g['dev']:
                ids=next(x['ids'] for x in g['dev'][mode] if x['case']==case)
                p=lang.start(d,ids)
                for y in body:
                    if y not in p.allowed():break
                    p.feed(y)
                assert p.phase==(-1 if valid else 1)
            data.append([key(case),len(body),int(valid)])
    assert len(data)==len(meta)==128
    return sorted(data)


if __name__=='__main__':
    args=list(map(Path,sys.argv[1:]))
    data=check(*args)
    assert check(*args)==data
    print(json.dumps(data,separators=(',',':')))
