"""Score both policies against the original near prompts on the open grading host."""
from pathlib import Path
from hashlib import sha256
import sys
import json
from tokenizers import Tokenizer
from desks import TOKEN,key,JUDGE,DESKS
from desk_grade import compare,charge
from desk_serve import load
from call_language import Language,END


def judge(where,source,ref,tok):
    assert sha256(tok.read_bytes()).hexdigest()==TOKEN
    tasks=load(source)
    doc=json.loads(ref.read_bytes())
    assert key(doc)==JUDGE
    lang=Language(Tokenizer.from_file(str(tok)),tasks)
    logs=list(map(json.loads,(where/'events.jsonl').read_bytes().splitlines()))
    assert logs[-1]['event']=='complete'
    rows=[]
    for x in logs:
        if x['event']!='decode':continue
        a=x['arm']
        d,m=a.split('_')
        assert d in DESKS and m in ('earlier','turn')
        book={q['case']:q for q in doc['dev'] if q['action'] in DESKS[d].split()}
        items=tasks[d]['dev']['near']
        blob=(where/(a+'.private')).read_bytes()
        answers=json.loads(blob)
        assert key(items)==x['inputs'] and sha256(blob).hexdigest()==x['output']
        assert answers.keys()==book.keys()
        charge(items,answers,logs,a)
        grade=[]
        for q in items:
            k=q['case']
            g=lang.start(d,q['ids'])
            a0=answers[k]
            for y in a0:g.feed(y)
            assert g.phase==-1 and a0[-1]==END and END not in a0[:-1] and len(a0)<=48
            text=lang.text(a0[:-1])
            mark=compare(text,True,book[k])
            assert mark['valid']
            ans=[u.split('=',1)for u in text.split('|')[1:]]
            want=book[k]['args']
            mark['arity']=len(ans)==len(want)
            mark['values']=[v for t,v in ans]==[v for t,v in want]
            mark['roles']=[t for t,v in ans]==[t for t,v in want]
            grade.append(mark)
        rows.append(dict(arm=a,output=x['output'],grade=grade))
    assert len(rows)==12
    return json.dumps(rows,separators=(',',':'),sort_keys=True)


if __name__=='__main__':
    args=list(map(Path,sys.argv[1:]))
    out=judge(*args)
    assert out==judge(*args)
    print(out)
