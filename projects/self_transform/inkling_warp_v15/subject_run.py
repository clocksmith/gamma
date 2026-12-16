"""Ordinary retrieval under an unchanged grammar. No new model parameters."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter as clock
import sys
from desks import DESKS,key
from desk_serve import load,predict,INPUTS
from mask import attach,Resident,runtime,emit,check
from smallfit import ceiling
from call_language import Language,USER
from call_head import decoder

PIN='143569237508df48b3df2d93f5750441866996db50494d88f848ec264ed89b97'
MODES=('eight','subject')


def requests(path,tasks):
    b=path.read_bytes()
    check(sha256(b).hexdigest()==PIN,'selection')
    table=json.loads(b)
    check(set(table)==set(DESKS),'domains')
    for d,arms in table.items():
        check(set(arms)==set(MODES),'arms')
        for m,qs in arms.items():
            for q,r in zip(qs,tasks[d]['dev']['catalog'],strict=True):
                old=r['ids']
                j=old.index(USER)
                n=len(old)-j
                check(q['case']==r['case'] and set(q)=={'case','ids'} and len(q['ids'])<=512,'case')
                check(q['ids'][:j]==old[:j] and q['ids'][-n:]==old[j:],'question')
                check(q['ids'].count(USER)==(5 if m=='subject' else 9),'count')
    return table


def run(source,path,out):
    start=clock()
    runtime('st15_subject','desks.json:fit-catalog-schema + subject.json:dev,retain')
    tasks=load(source)
    table=requests(path,tasks)
    resident=Resident(attach())
    language=Language(resident.tok,tasks)
    emit(event='retrieval',selection=PIN,input=INPUTS,schema=sha256(language.schema).hexdigest())
    for i,d in enumerate(DESKS):
        for j in range(2):
            m=MODES[(i+j)%2]
            arm=d+'_'+m
            rows=table[d][m]
            with decoder(resident,language,d,None):
                emit(event='active',arm=arm,**resident.facts())
                predict(resident,rows,arm,out)
            resident.verify(arm,full=j==1)
            check(clock()-start<105*60,'time')
    emit(event='complete',seconds=clock()-start,peak_kib=ceiling())


def grade(source,path,out,reference,vocabulary):
    from tokenizers import Tokenizer
    from desks import TOKEN,JUDGE
    from desk_grade import compare,charge
    from call_language import END
    tasks=load(source)
    table=requests(path,tasks)
    # Only the grading host runs this function, after the worker finishes.
    ref=json.loads(reference.read_bytes())
    assert key(ref)==JUDGE and sha256(vocabulary.read_bytes()).hexdigest()==TOKEN
    gold={q['case']:q for q in ref['dev']}
    lang=Language(Tokenizer.from_file(str(vocabulary)),tasks)
    log=list(map(json.loads,(out/'events.jsonl').read_bytes().splitlines()))
    assert log[-1]['event']=='complete'
    result=[]
    for x in log:
        if x['event']!='decode':continue
        a=x['arm']
        d,m=a.split('_')
        rows=table[d][m]
        b=(out/(a+'.private')).read_bytes()
        assert key(rows)==x['inputs'] and sha256(b).hexdigest()==x['output']
        chosen=json.loads(b)
        charge(rows,chosen,log,a)
        assert set(chosen)=={q['case'] for q in rows}
        marks=[]
        for r in rows:
            q=gold[r['case']]
            assert q['action'] in DESKS[d].split()
            g=lang.start(d,r['ids'])
            ids=chosen[r['case']]
            for t in ids:g.feed(t)
            assert g.phase==-1 and ids[-1]==END and END not in ids[:-1] and len(ids)<=48
            mark=compare(lang.text(ids[:-1]),True,q)
            assert mark['valid']
            marks.append(mark)
        result.append(dict(arm=a,output=x['output'],grade=marks))
    assert len(result)==12
    return json.dumps(result,sort_keys=True,separators=(',',':'))


if __name__=='__main__':
    args=list(map(Path,sys.argv[1:]))
    if len(args)==3:
        run(*args)
    else:
        text=grade(*args)
        assert grade(*args)==text
        print(text)
