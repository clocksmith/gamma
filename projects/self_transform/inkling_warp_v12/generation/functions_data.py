"""Authored training supports and disjoint development prompts, never the public-teacher screen."""
from __future__ import annotations
import json
from pathlib import Path
import math
from corpus import USER,END,PREFACE,MODEL,STOP,TK,digest
from read_cases import need,pin
from lang_inputs import RULES as OLD
from semantics import Grammar,result,GRID
from target_loss import order

FIT=[
 ('hearth','a beats b','a plus 6','b minus 3','>','a + 6','b - 3'),
 ('badge','a equals b','b minus 2','a times b','==','b - 2','a * b'),
 ('valve','a is strictly smaller than b','b plus 4','a minus 3','<','b + 4','a - 3'),
 ('kiln','a is no larger than b','their sum','their product','<=','a + b','a * b'),
 ('arch','a is at least b','a minus b','twice b','>=','a - b','2 * b'),
 ('rim','a differs from b','a plus b','a plus 2','!=','a + b','a + 2'),
 ('ledger','a is less than b','three times a','b plus 8','<','3 * a','b + 8'),
 ('plume','a is greater than b','a plus 1','b minus 7','>','a + 1','b - 7')
]
DEV=[
 ('paddle','a is strictly smaller than b','their product','a plus 4'),
 ('clockwise','a and b agree','b plus 7','a minus b'),
 ('pencil','a exceeds b','a minus 5','twice a'),
 ('beacon','a is no smaller than b','b minus 1','a plus 5'),
 ('feather','a and b differ','b minus a','a times b'),
 ('brook','a is at most b','a plus b','b minus 2'),
 ('chime','a exceeds b','three times a','a minus 6'),
 ('moss','a is below b','b plus 1','b minus a')
]
SYNTAX=('Hemlock uses fn name(a, b) { if (condition) { return expression; } return alternative; }. '
        'Use == for equality, != for inequality, and ordinary comparison operators. ')
TASK='Write a Hemlock function named '
SUFFIX=' Output only one function with simple arithmetic and conditional returns. No calls, code fences, comments or explanation.'


def goal(k,a,b):
    return {
        'hearth':a+6 if a>b else b-3,'badge':b-2 if a==b else a*b,
        'valve':b+4 if a<b else a-3,'kiln':a+b if a<=b else a*b,
        'arch':a-b if a>=b else 2*b,'rim':a+b if a!=b else a+2,
        'ledger':3*a if a<b else b+8,'plume':a+1 if a>b else b-7,
        'paddle':a*b if a<b else a+4,'clockwise':b+7 if a==b else a-b,
        'pencil':a-5 if a>b else 2*a,'beacon':b-1 if a>=b else a+5,
        'feather':b-a if a!=b else a*b,'brook':a+b if a<=b else b-2,
        'chime':3*a if a>b else a-6,'moss':b+1 if a<b else b-a
    }[k]


def prompt(q):
    k,cond,y,n=q[:4]
    return TASK+f'{k} with two integer arguments a and b. If {cond}, return {y}. Otherwise return {n}.'+SUFFIX


def correct(q):
    k,_,_,_,op,left,right=q
    return 'fn '+k+'(a, b) {\n    if (a '+op+' b) { return '+left+'; }\n    return '+right+';\n}'


def supports(tok):
    encode=lambda z:tok.encode(z,add_special_tokens=False).ids
    need(encode(END)==[STOP],'end')
    need(len(set(q[0] for q in FIT+DEV+OLD))==32,'names')
    need(len(FIT)==len(DEV)==8,'size')
    train=[]
    for q in FIT:
        k=q[0]
        s=correct(q)
        tree=Grammar(s).program(k)
        need(all(result(tree,dict(a=a,b=b))==goal(k,a,b) for a,b in GRID),'fit reference')
        ids=encode(PREFACE+USER+prompt(q)+END+MODEL)
        out=encode(s+END)
        need(tok.decode(out[:-1],skip_special_tokens=False)==s and out[-1]==STOP,'round trip')
        train.append(dict(case=k,ids=ids,goal=out))
    prefix=PREFACE+''.join(USER+prompt(q)+END+MODEL+correct(q)+END for q in FIT[:4])
    dev={name:{v[0]:encode(p+USER+note+prompt(v)+END+MODEL) for v in DEV}
            for name,p,note in (('base',PREFACE,''),('syntax',PREFACE,SYNTAX),('shots',prefix,''))}
    need(max(len(z) for d in dev.values() for z in d.values())+96<=1024,'budget')
    prec=encode(prefix)
    need(all(v[:len(prec)]==prec for v in dev['shots'].values()),'reusable prefix')
    summary=dict(train={v['case']:dict(n=len(v['ids']),target=len(v['goal']),sha=pin(v)) for v in train},
        dev={k:{n:dict(sha=pin(ids),n=len(ids)) for n,ids in r.items()} for k,r in dev.items()},
        common=len(prec),order=[[b[0]['case'] for b in order(train,i)] for i in range(4)])
    return train,dev,summary


if __name__=='__main__':
    from tokenizers import Tokenizer
    import sys
    need(digest(Path(sys.argv[1]).read_bytes())==TK,'tokenizer')
    print(json.dumps(supports(Tokenizer.from_file(sys.argv[1]))[2],indent=1,sort_keys=True))
