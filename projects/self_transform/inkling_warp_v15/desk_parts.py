"""Break down field errors without exporting text or target names. Private grading host only."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from tokenizers import Tokenizer
from desks import DESKS, METHODS, JUDGE, TOKEN, key
from desk_grade import compare
from desk_report import verified


def separate(text,ended,ref):
    grade=compare(text,ended,ref)
    names=values=bag=length=False
    if grade['valid']:
        pairs=[[v.strip() for v in q.split('=')] for q in text.strip().split('|')[1:]]
        want=ref['args']
        pick=lambda a,i:[r[i] for r in a]
        names=pick(pairs,0)==pick(want,0)
        values=pick(pairs,1)==pick(want,1)
        bag=sorted(pick(pairs,1))==sorted(pick(want,1))
        length=len(pairs)==len(want)
    assert grade['fields']==(names and values)
    return grade,dict(names=names,values=values,bag=bag,length=length)


def decompose(label,root,judge,tokfile):
    book=json.loads(judge.read_bytes())
    assert key(book)==JUDGE and sha256(tokfile.read_bytes()).hexdigest()==TOKEN
    tok=Tokenizer.from_file(str(tokfile))
    answers={q['case']:q for q in book['dev']}
    logs=json.loads((Path('receipts')/(label+'.score.json')).read_bytes())
    arms=[d+'_'+m for d in DESKS for m in METHODS]
    checks=verified(label,arms)[1]
    out=[]
    for a in arms:
        src=(root/(a+'.private')).read_bytes()
        old,=[row for row in logs if row['arm']==a]
        assert sha256(src).hexdigest()==old['output']
        known={q['case']:q for q in checks[a]}
        rows={}
        for name,ids in json.loads(src).items():
            ended=ids[-1]==200010
            text=tok.decode(ids[:-1] if ended else ids,skip_special_tokens=False)
            grade,flags=separate(text,ended,answers[name])
            assert grade==known[key(name)]
            rows[key(name)]=flags
        assert rows.keys()==known.keys()
        out.append(dict(arm=a,extra=rows))
    return out


if __name__=='__main__':
    label,*paths=sys.argv[1:]
    print(json.dumps(decompose(label,*map(Path,paths)),separators=(',',':'),sort_keys=True))
