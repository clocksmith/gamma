"""Compare text as a typed call, with a separate literal canonicalization."""
import json,re,sys
from pathlib import Path
from slot_data import digest,TK,LIMIT,STOP,pin,need

NAME=re.compile(r'^[a-z_]+$')


def parsed(text):
    fields=text.strip().split('|')
    action=fields[0].strip()
    if not NAME.fullmatch(action) or len(fields)<2:return None
    slots=[]
    for raw in fields[1:]:
        title,separator,value=raw.strip().partition('=')
        key=title.strip()
        v=value.strip()
        if not separator or not v or '=' in v or not NAME.fullmatch(key) or re.search(r'[\n\r]',v):return None
        slots.append([key,v])
    return (action,slots)


def canonical(text):
    return re.sub(r'\s*([|=])\s*',r'\1',text.strip())


def prediction(out,ended,target):
    query=parsed(out) if ended else None
    act,args=query if query else ('',[])
    title=out.partition('|')[0].strip()
    right=bool(query and act==target['action'] and args==target['args'])
    need(right==(ended and canonical(out)==target['target']),'checker difference')
    def tile(values):return [[a,digest(v)] for a,v in values]
    return dict(exact=right,literal=ended and out==target['target'],valid=bool(query),ended=ended,
                action=ended and title==target['action'],arguments=bool(query and args==target['args']),
                expected=tile(target['args']),observed=tile(args),title=digest(title),
                surface=digest(out),normalized=digest(canonical(out)))


def grade(path,layout,cases,tok,arm):
    need(pin(cases)==layout['metadata'],'judge material')
    raw=(path/(arm+'.private')).read_bytes()
    info=json.loads((path/(arm+'.json')).read_bytes())
    need(digest(raw)==info['sha'] and info['name']==arm,'changed or mismatched output')
    pred=json.loads(raw)
    need(set(pred)=={q['case'] for q in cases['dev']} and len(pred)==128,'coverage')
    items={}
    for r in cases['dev']:
        k=r['case'];v=pred[k]
        need(1<=len(v)<=LIMIT and STOP not in v[:-1] and all(type(x)==int and 0<=x<200058 for x in v),'stream')
        ended=v[-1]==STOP
        need(ended or len(v)==LIMIT,'truncated')
        out=tok.decode(v[:-1] if ended else v,skip_special_tokens=False)
        items[k]=dict(**prediction(out,ended,r),id_hash=pin(v),n=len(v))
    totals={tag:sum(q[tag] for q in items.values()) for tag in ('exact','literal','valid','ended','action','arguments')}
    return dict(arm=arm,results=items,metrics=totals,sha=info['sha'],outside_veto=totals['exact']>=64)


if __name__=='__main__':
    from tokenizers import Tokenizer
    folder,layout,judge,tokenizer,arm=sys.argv[1:]
    need(digest(Path(tokenizer).read_bytes())==TK,'tokenizer')
    tasks=json.loads(Path(layout).read_bytes())
    print(json.dumps(grade(Path(folder),tasks,json.loads(Path(judge).read_bytes()),
                     Tokenizer.from_file(tokenizer),arm),indent=1,sort_keys=True))
