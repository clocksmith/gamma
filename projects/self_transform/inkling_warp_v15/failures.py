"""Recompute both development decoders on Mars. Export error categories and digests only."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from desks import key,inputs,TOKEN,DESKS


def token_counts(data,tokenizer):
    from tokenizers import Tokenizer
    assert sha256(tokenizer.read_bytes()).hexdigest()==TOKEN
    tokenizer=Tokenizer.from_file(str(tokenizer))
    counts=Counter()
    for _,fit,_,_ in data:
        for row in fit:
            goal=row['target']
            enc=tokenizer.encode(goal,add_special_tokens=False)
            assert enc.ids+[200010]==row['goal']
            section=['operation']*len(row['action'])
            for label,v in row['args']:
                section+=['separator']+['role']*len(label)+['separator']+['value']*len(v)
            assert len(section)==len(goal)
            for start,end in enc.offsets:
                categories=set(section[start:end])
                counts[next(iter(categories)) if len(categories)==1 else 'mixed']+=1
            counts['end']+=1
    assert sum(counts.values())==2717
    return counts


def classify(pred,item,onboard,available):
    name,slots=pred
    right=item['args']
    assert name in onboard and 1<=len(slots)<=4
    words=item['text'].split()
    start=0
    for role,v in slots:
        assert role in available and v
        phrase=v.split()
        i=next(i for i in range(start,len(words)) if words[i:i+len(phrase)]==phrase)
        start=i+len(phrase)
    got=[b for a,b in slots]
    want=[b for a,b in right]
    if slots==right:
        err='correct' if name==item['action'] else 'operation only'
    elif got==want:
        err='role'
    elif len(got)<len(want):
        err='too few'
    elif len(got)>len(want):
        err='too many'
    else:
        err='different value'
    return [key(pred),int(name==item['action']),err]


def audit(folder,source,study,readout,taps,teacher,tokenizer):
    import torch as t
    from field_data import states
    from read_grade import records
    from ranges import decode,packed,infer,spans
    from taps import unpack
    t.set_num_threads(1)
    data=list(inputs(folder))
    truth={r['case']:r for r in json.loads((folder/'slot-judge.json').read_bytes())['dev']}
    for z in truth.values():spans(z)
    old=states(folder,source)
    dev=[(d,r) for d,f,v,q in data for r in q]
    h=records(old,source,study,6)
    info=json.loads((readout/'summary.json').read_bytes())['6-0.5']
    mu,p,labels,fields,link=decode((readout/info['sha']).read_bytes(),info)
    z,_=packed(dev,h,mu)
    regular=infer(z,dev,p,labels,fields,link)
    saved={key(r['case']):classify(pair,truth[r['case']],DESKS[d].split(),fields)
           for (d,r),pair in zip(dev,regular,strict=True)}
    global_meta=json.loads((teacher/'summary.json').read_bytes())[1]
    assert global_meta['sha']=='4eb7b46bed666a301e67457e2c49a2ceaddd9415601873058ce8d810ed0c0d1d'
    *_,pairing=decode((teacher/global_meta['sha']).read_bytes(),global_meta)
    book=json.loads((taps/'summary.json').read_bytes())
    pairs=[]
    for d,f,val,q in data:
        digest,cost=book[d+'-response']
        b=(taps/digest).read_bytes()
        assert len(b)==cost and sha256(b).hexdigest()==digest
        mean,p,actions,names=unpack(b)
        assert actions==DESKS[d].split()
        items=[(d,r) for r in q]
        out=infer(packed(items,old,mean)[0],items,p,actions,names,pairing)
        for r,choice in zip(q,out,strict=True):
            ref=truth[r['case']]
            row=key(r['case'])
            pairs.append([row,classify(choice,ref,actions,names),saved[row]])
    return dict(fit=token_counts(data,tokenizer),rows=sorted(pairs))


if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
