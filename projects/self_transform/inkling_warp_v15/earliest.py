"""Classify the first observable disagreement. Recheck the open score independently."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from desks import DESKS,TOKEN,JUDGE,key
from desk_grade import compare
from desk_report import verified
from recount import RAW,read


def where(g,text,r):
    if not g['valid']:return 'syntax'
    if not g['action']:return 'action'
    pairs=[list(map(str.strip,p.split('='))) for p in text.strip().split('|')[1:]]
    want=r['args']
    for i,(x,y) in enumerate(zip(pairs,want)):
        if x==y:continue
        if x in want[i+1:]:return 'omission'
        if y in pairs[i+1:]:return 'insertion'
        if x[1]==y[1]:return 'role'
        if x[0]!=y[0]:return 'both'
        if x[1].startswith(y[1]+' '):return 'long'
        if y[1].startswith(x[1]+' '):return 'short'
        return 'span'
    if len(pairs)<len(want):return 'omission'
    if len(pairs)>len(want):return 'insertion'
    return 'exact'


def classify(label,root,judge,tokenizer):
    from tokenizers import Tokenizer
    assert __debug__ and sha256(tokenizer.read_bytes()).hexdigest()==TOKEN
    tok=Tokenizer.from_file(str(tokenizer))
    doc=read(judge)
    assert key(doc)==JUDGE
    lookup={r['case']:r for r in doc['dev']}
    groups=read(RAW/(label+'.score.json'))
    verified(label,[x['arm'] for x in groups])
    result={}
    for r in groups:
        a=r['arm']
        desk,mode=a.split('_')
        src=(root/label/(a+'.private')).read_bytes()
        assert sha256(src).hexdigest()==r['output']
        old={q['case']:q for q in r['grade']}
        for name,x in json.loads(src).items():
            target=lookup[name]
            assert target['action'] in DESKS[desk].split()
            end=x[-1]==200010
            text=tok.decode(x[:-1] if end else x,skip_special_tokens=False)
            g=compare(text,end,target)
            assert all(old[key(name)][k]==v for k,v in g.items())
            code=where(g,text,target)
            assert g['exact']==(code=='exact')
            result.setdefault(mode,{})[key(name)]=code
    assert all(len(s)==128 for s in result.values())
    return result


if __name__=='__main__':
    root,judge,tok=map(Path,sys.argv[1:4])
    ans={k:classify(k,root,judge,tok) for k in sys.argv[4:]}
    assert ans=={k:classify(k,root,judge,tok) for k in ans}
    print(json.dumps(ans,separators=(',',':'),sort_keys=True))
