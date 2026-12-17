"""Post-protocol replay of a less expensive application path, without another GPU run."""
import json
from pathlib import Path
from statistics import median
import sys

from verify import HERE, KINDS, MODES, DESIGNS, check, verify, regrade, referee


def compose(tokenizer):
    cases=check()
    graded=regrade(tokenizer)
    data=graded['answers.json']
    scores=graded['scores.json']
    pack=json.loads((HERE/'receipts/inputs.json').read_bytes())
    calls,_=verify(HERE/'receipts/amd',pack)
    cpu=json.loads((HERE/'receipts/control.json').read_bytes())
    by={(x['mode'],x['id']):x for x in data}
    routes={}
    # Cost of selecting the branch is not measured. Give each code source
    # the same frozen ordinary-language search parser. No answer-dependent routing.
    for m in MODES:
        routes[m]=[]
        for i,r in enumerate(cases):
            assert r['id']==cpu[i]['id']
            a=by[m,r['id']]
            bits={k:a[k] for k in ('ended','text')}
            bits['action']=cpu[i]['action']
            grade=referee.grade(r['id'],**bits)
            assert grade['code']==a['code']
            gpu=calls[m,'code',i]
            routes[m].append(dict(id=r['id'],both=grade['search'] and grade['code'],
                search=grade['search'],code=grade['code'],code_ms=gpu['settled'],
                search_ms=cpu[i]['search_ns']/1e6,first=gpu['firstCall']))
    totals={}
    for m,rows in routes.items():
        cost=[r['search_ms']+r['code_ms'] for r in rows]
        totals[m]=dict(both=sum(r['both'] for r in rows),med_s=round(median(cost)/1000,5),
                       total_s=round(sum(cost)/1000,5))
    return cases,by,calls,scores,dict(totals=totals,rows=routes)


if __name__=='__main__':
    _,_,_,_,result=compose(Path(sys.argv[1]))
    output=HERE/'routes.json'
    data=json.dumps(result,indent=2,sort_keys=True)+'\n'
    if sys.argv[2:] == ['write']:
        output.write_text(data)
    else:
        assert output.read_text()==data
    print(json.dumps(result['totals']))
