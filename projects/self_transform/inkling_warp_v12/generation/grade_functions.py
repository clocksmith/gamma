"""The reference parser and public rules are imported without changing their truth functions."""
from pathlib import Path
import json,sys,os
from read_cases import pin,need
from translate import translate
from semantics import Grammar,result,GRID,FENCE
from functions_data import goal,supports
from corpus import STOP


def one(k,text):
    try:
        ast=Grammar(text).program(k)
        hits=sum(result(ast,dict(a=a,b=b))==goal(k,a,b) for a,b in GRID)
        return dict(parse=True,tree=ast,hits=hits)
    except (ValueError,RecursionError):return dict(parse=False,hits=0)


def score(k,text,end):
    raw=one(k,text)
    m=FENCE.fullmatch(text.strip())
    wrapped=one(k,m[1]) if m else raw
    try:
        source,expr=translate(text)
        recovered=one(k,expr)
    except (ValueError,SyntaxError,TypeError,RecursionError,OverflowError):
        source='other'
        recovered=dict(parse=False,hits=0)
    return dict(end=end,source=source,raw=raw,fence=bool(m),normalized=wrapped,converted=recovered,
                success=bool(end and raw['hits']==324),semantic=bool(end and recovered['hits']==324))


def main():
    from tokenizers import Tokenizer
    mode,folder,model=sys.argv[1:]
    need(mode in ('--progress','--score'),'mode')
    p=Path(folder)
    tok=Tokenizer.from_file(model)
    _,requests,s=supports(tok)
    need(s==json.loads(Path('functions.json').read_bytes()),'cases')
    for q in sorted(p.glob('*.private')):
        tag=q.stem
        meta=p/(tag+'.json')
        if mode=='--progress' and not meta.exists():continue
        info=json.loads(meta.read_bytes())
        ids=json.loads(q.read_bytes())
        need(info['work']['output_ids']==pin(ids) and set(ids)==set(requests['base']),'membership')
        scores={}
        for k,v in ids.items():
            need(v and len(v)<=96 and all(type(x)==int and 0<=x<200058 for x in v) and STOP not in v[:-1],'output')
            last=v[-1]==STOP
            need(last or len(v)==96,'cap')
            body=tok.decode(v[:-1] if last else v,skip_special_tokens=False)
            scores[k]=dict(n=len(v),sha=pin(v),**score(k,body,last))
        if mode=='--score':
            target=p/(tag+'-scored.json')
            blob=json.dumps(scores,sort_keys=True,indent=1)+'\n'
            if target.exists():need(target.read_text()==blob,'changed')
            else:target.write_text(blob)
        print(tag,'correct',sum(v['success'] for v in scores.values()),
              'translated',sum(v['semantic'] for v in scores.values()),
              'raw grammar',sum(v['raw']['parse'] for v in scores.values()),
              'ends',sum(v['end'] for v in scores.values()))


if __name__=='__main__':main()
