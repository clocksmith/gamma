"""Recover the exact field order, first decision and prefix charges on the grader."""
from hashlib import sha256
from pathlib import Path
import sys
from tokenizers import Tokenizer
from desks import JUDGE,TOKEN
from desk_grade import compare,charge
from pair_order import *


def verify(where,parent,judge,tokenizer,source):
    ref=json.loads(judge.read_bytes())
    assert key(ref)==JUDGE and sha(tokenizer.read_bytes())==TOKEN
    tasks=load(source)
    lang=Order(Tokenizer.from_file(str(tokenizer)),tasks)
    lib=book(lang,tasks)
    library=dict(json.loads(zlib.decompress(lib)))
    records=list(map(json.loads,(where/'events.jsonl').read_bytes().splitlines()))
    assert records[-1]['event']=='complete'
    entry,=[q for q in records if q['event']=='library']
    if entry['zlib']==zlib.ZLIB_RUNTIME_VERSION:
        assert entry['digest']==sha(lib) and entry['size']==len(lib)
    result=[]
    for r in records:
        if r['event']!='decode':continue
        arm=r['arm']
        d,lang.order=arm.split('_')
        assert d in DESKS and lang.order in ORDERS
        keys={q['case']:q for q in ref['dev'] if q['action'] in DESKS[d].split()}
        earlier=(parent/(d+'_near.private')).read_bytes()
        items,actions=compose(lang,tasks,d,library,earlier)
        condition,=[q for q in records if q['event']=='condition' and q['arm']==arm]
        assert r['inputs']==key(items) and condition['parent']==sha(earlier)
        assert condition['choices']==key(actions)
        file=(where/(arm+'.private')).read_bytes()
        answers=json.loads(file)
        assert r['output']==sha(file) and answers.keys()==keys.keys()==actions.keys()
        charge(items,answers,records,arm)
        grade=[]
        for row in items:
            k=row['case']
            tokens=answers[k]
            g=lang.start(d,row['ids'])
            for x in tokens:g.feed(x)
            assert 0<len(tokens)<=MAX and g.phase==-1 and tokens[-1]==END and END not in tokens[:-1]
            args=parse(lang.text(tokens[:-1]),lang.order)
            text=actions[k]+'|'+expression(args,'name')
            item=compare(text,True,keys[k])
            assert item['valid']
            gold=keys[k]['args']
            item['roles']=[t for t,v in args]==[t for t,v in gold]
            item['values']=[v for t,v in args]==[v for t,v in gold]
            item['arity']=len(args)==len(gold)
            item['output_ids']=key(tokens)
            grade.append(item)
        result.append(dict(arm=arm,output=r['output'],grade=grade))
    assert len(result)==12
    return (json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()


if __name__=='__main__':
    args=[Path(f).resolve() for f in sys.argv[1:]]
    data=verify(*args)
    assert data==verify(*args)
    sys.stdout.buffer.write(data)
