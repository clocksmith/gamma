"""Independent host-only comparison to the open references, without sending an answer back."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tokenizers import Tokenizer
from desks import DESKS, METHODS, JUDGE, TOKEN, key

NAME=re.compile(r'[a-z_]+')


def compare(text,ended,r):
    title,*parts=text.strip().split('|')
    title=title.strip()
    args=[]
    parsed=ended and bool(NAME.fullmatch(title)) and bool(parts)
    for x in parts:
        k,sep,v=x.partition('=')
        k,v=k.strip(),v.strip()
        if not (sep and NAME.fullmatch(k) and v and not re.search(r'[=\r\n]',v)):parsed=False
        args.append([k,v])
    action=ended and title==r['action']
    fields=parsed and args==r['args']
    good=action and fields
    canonical=re.sub(r'\s*([|=])\s*',r'\1',text.strip())
    assert good==(ended and canonical==r['target'])
    return {'case':key(r['case']),'answer':key(text),'exact':bool(good),'action':bool(action),
            'fields':bool(fields),'valid':bool(parsed),'ended':bool(ended)}


def charge(items,raw,events,arm):
    """Reconstruct the private batch order, hashes and token charges independently."""
    ordered=sorted(items,key=lambda x:(len(x['ids']),x['case']))
    start=0
    for row in events:
        if row.get('arm')!=arm or row['event']!='batch':continue
        members=ordered[start:start+row['items']]
        seq=[r['ids'] for r in members]
        answers={r['case']:raw[r['case']] for r in members}
        assert key(seq)==row['inputs'] and key(answers)==row['output_ids']
        assert row['nodes']==len({tuple(v[:i]) for v in seq for i in range(1,len(v)+1)})
        assert sum(map(len,seq))==row['prefix'] and sum(map(len,answers.values()))==row['emitted']
        start+=len(members)
    assert start==len(raw)


def score(directory,judge,tokenizer,source,arms):
    body=source.read_bytes()
    assert sha256(body).hexdigest()=='115e656fc05a1a4bdc4c7fdf1ea4173b2a0fa6ef2e95ec32554cbd71ac6dff54'
    tasks=json.loads(body)
    meta=json.loads(judge.read_bytes())
    assert key(meta)==JUDGE and sha256(tokenizer.read_bytes()).hexdigest()==TOKEN
    tok=Tokenizer.from_file(str(tokenizer))
    events=[r for r in map(json.loads,(directory/'events.jsonl').read_bytes().splitlines())]
    assert events[-1]['event']=='complete'
    decoded={r['arm']:r for r in events if r['event']=='decode'}
    assert set(decoded)==set(arms)
    for arm in arms:
        d=arm.split('_')[0]
        ref={r['case']:r for r in meta['dev'] if r['action'] in DESKS[d].split()}
        file=(directory/(arm+'.private')).read_bytes()
        assert sha256(file).hexdigest()==decoded[arm]['output']
        raw=json.loads(file)
        assert raw.keys()==ref.keys()
        mode=arm.split('_')[1]
        if mode not in METHODS:mode='catalog'
        items=tasks[d]['dev'][mode]
        assert decoded[arm]['inputs']==key(items)
        charge(items,raw,events,arm)
        results=[]
        for k,v in raw.items():
            assert 0<len(v)<=48 and all(type(t)==int and 0<=t<200058 for t in v)
            assert 200010 not in v[:-1] and (v[-1]==200010 or len(v)==48)
            text=tok.decode(v[:-1] if v[-1]==200010 else v,skip_special_tokens=False)
            results.append(compare(text,v[-1]==200010,ref[k]))
        yield dict(arm=arm,output=decoded[arm]['output'],grade=results)


if __name__=='__main__':
    arms=[d+'_'+m for d in DESKS for m in METHODS] if len(sys.argv)==5 else sys.argv[5:]
    results=list(score(*map(Path,sys.argv[1:5]),arms))
    print(json.dumps(results,sort_keys=True,separators=(',',':')))
