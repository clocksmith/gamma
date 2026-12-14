"""Hash every requested prefix, fitting batch and eligibility-relevant input without labels."""
from __future__ import annotations
import json,sys
from pathlib import Path
import build_jobs as data
from build_jobs import need,sha,pin,LIMIT,canonical
from call_schedule import retrieve,group_requests


def nodes(seqs):
    return len({tuple(x[:i+1]) for x in seqs for i in range(len(x))})


def groups(task,examples,tok):
    train,queries=examples['fit'],examples['dev']
    need(len(train)==256 and len(queries)==48,'membership')
    need(len({v['case'] for v in train+queries})==304,'ids')
    for v in train+queries:
        need(tok.encode(data.prompt(task,v['text'])).ids==v['ids'],'prefix')
    for v in train:
        need(tok.encode(v['target']+data.END).ids==v['goal'],'tokenization')
    for v in queries:need(set(v)=={'case','text','ids'},'development labels')
    demos=retrieve(train,queries)
    blocks={k:{} for k in ('base','fixed','retrieved')}
    picks={}
    for query,ranked in zip(queries,demos,strict=True):
        key=query['case']
        blocks['base'][key]=query['ids']
        for arm,chosen in (('fixed',train[:4]),('retrieved',list(reversed(ranked)))):
            prompt=data.prompt(task,query['text'],chosen)
            index=tok.encode(prompt).ids
            need(len(index)+LIMIT<=512 and index.count(data.STOP)==11,'context')
            blocks[arm][key]=index
            picks.setdefault(arm,{})[key]=[z['case'] for z in chosen]
    packaged={}
    for arm,items in blocks.items():
        measure=[]
        for part in group_requests(items):
            batch=sorted(part,key=lambda k:(len(items[k]),k))
            seqs=[items[k] for k in batch]
            measure.append(dict(keys=batch,prefix=sum(map(len,seqs)),nodes=nodes(seqs),stored=pin(seqs)))
        need(sum(len(q['keys']) for q in measure)==48 and max(q['nodes'] for q in measure)<=825,'prefix batch')
        packaged[arm]=measure
    fit={}
    for epoch in range(4):
        seq=sorted(train,key=lambda r:sha('IW12/gen/'+str(epoch)+'/'+r['case']))
        stats=[]
        for i in range(0,256,8):
            batch=seq[i:i+8]
            ids=[r['ids']+r['goal'][:-1] for r in batch]
            n=sum(len(r['goal']) for r in batch)
            need(n<=512 and max(map(len,ids))<=512 and nodes(ids)<=900,'training prefix tree')
            stats.append(dict(keys=[r['case'] for r in batch],n=n,nodes=nodes(ids)))
        fit[str(epoch)]=stats
    manifest=dict(task=task,fit=fit,requests=packaged,demos=picks,inputs=pin(examples),targets=sum(q['n'] for q in fit['0']),
                  max_serial=max(sum(len(z['ids'])+len(z['goal'])-1 for z in train if z['case'] in r['keys'])
                                 for steps in fit.values() for r in steps))
    return blocks,manifest


def read(path):return json.loads(Path(path).read_bytes())


if __name__=='__main__':
    from tokenizers import Tokenizer
    need(sha(Path(sys.argv[2]).read_bytes())==data.TK,'tokenizer')
    tokenizer=Tokenizer.from_file(sys.argv[2])
    for task in data.CONTRACT:
        src=read(Path(sys.argv[1])/(task+'-inputs.json'))
        requests,s=groups(task,src,tokenizer)
        need(s['inputs']==read(Path(__file__).parent/(task+'-index.json'))['inputs'],'publication')
        visible=read(Path(__file__).parent/(task+'-index.json'))['visible']
        need(set(v['group'] for v in visible['fit']).isdisjoint({v['group'] for v in visible['dev']}),'groups')
        data.write(Path(sys.argv[3])/(task+'-schedule.json'),s)
        print(task,s['targets'],s['max_serial'],max(row['nodes'] for cols in s['fit'].values() for row in cols),
              {k:[len(v),sum(j['nodes'] for j in v)] for k,v in s['requests'].items()})
