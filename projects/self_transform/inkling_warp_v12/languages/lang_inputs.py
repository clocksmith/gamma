"""Public, development-only prompts. Keys and scoring rules stay outside inference."""
import json,hashlib
from pathlib import Path
from corpus import PREFACE,USER,END,MODEL,STOP,require
from read_cases import pin

FIXTURE='f2a27fd21f590803e40145318170094359a2316e8dd43c99ba213c9610adf37d'
RULES=[
 ('parcel','a is less than b','a plus 2','b minus 1'),
 ('freight','a equals b','twice a','a plus b plus 1'),
 ('knot','a is greater than b','a minus b','b minus a'),
 ('stair','a is at most b','b plus 3','a minus 2'),
 ('pocket','a is at least b','a plus b','b minus 4'),
 ('chalk','a differs from b','a times b','a plus 1'),
 ('counter','a equals b','0','a minus b plus 2'),
 ('plank','a is less than b','3 times b','a minus 3'),
 ('latch','a is greater than b','2 times a plus b','a plus 2'),
 ('crane','a differs from b','a plus b','a minus 6'),
 ('glade','a is at least b','a times b','2 times b'),
 ('stone','a is at most b','a minus 1','b plus 4'),
 ('drawer','a is greater than b','b plus 1','b minus 1'),
 ('hinge','a is less than b','b minus a','a plus b'),
 ('berry','a equals b','a plus 5','b minus 2'),
 ('spool','a differs from b','a minus 2','2 times b plus 1')
]
LIMIT={'hemlang':96,'aag1091':192}


def records(path):
    raw=Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==FIXTURE,'public development version')
    rows=[json.loads(v) for v in raw.splitlines() if v.strip()]
    keep=[r for r in rows if r['family']=='typed_edit']
    require(len(rows)==78 and len(keep)==15 and len(set(r['id'] for r in keep))==15,'roster')
    return keep


def panel(tok,path='yang-development.jsonl'):
    ids=lambda s:tok.encode(s,add_special_tokens=False).ids
    require(ids(END)==[STOP],'stop')
    docs={'hemlang':{},'aag1091':{}}
    for name,cond,pos,neg in RULES:
        docs['hemlang'][name]=(f'Write a Hemlock function named {name} with integer parameters a and b in that order. '
                        f'If {cond}, return {pos}. Otherwise return {neg}. '
                        'Use simple arithmetic and conditional returns. Output only this one function, no calls, comments, code fences or explanation.')
    for r in records(path):docs['aag1091'][r['id']]=r['prompt']
    meta={}
    for label,requests in docs.items():
        for k,prompt in requests.items():
            require(max(ids(prompt))<200000,'embedded marker')
            seq=ids(PREFACE+USER+prompt+END+MODEL)
            require(len(seq)+LIMIT[label]<=1024,'window')
            meta[k]=dict(group=label,length=len(seq),sha=pin(seq),cap=LIMIT[label])
            requests[k]=seq
    require(len(meta)==31,'unique tasks')
    return docs,meta


if __name__=='__main__':
    import sys
    from tokenizers import Tokenizer
    _,data=panel(Tokenizer.from_file(sys.argv[1]),sys.argv[2])
    print(json.dumps(data,indent=2,sort_keys=True))
