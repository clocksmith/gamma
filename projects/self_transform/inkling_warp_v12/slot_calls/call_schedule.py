"""Derive a matched retrieval control and evaluate the outside veto without any model."""
import sys,re,math,json,hashlib
from collections import Counter
from pathlib import Path
from slot_data import pin,need,digest,load,prompt,answer,USER,END,MODEL,HEADER,TK,STOP,LIMIT

RANKS=(4,32,1,2,8,16)
ORDERS=[f'{x}-{y}-{z}' for x in ('features','words') for y in ('features','words') for z in ('free','one','typed')]


def read(p):return json.loads(Path(p).read_bytes())


def terms(text):
    x=['#'+s+'#' for s in text.casefold().split()]
    bag=Counter()
    for w in x:
        bag['w'+w]+=2.
        for k in (3,4):
            for j in range(len(w)-k+1):bag[w[j:j+k]]+=1.
    return bag


def retrieve(train,requests):
    fit=[terms(s['text']) for s in train]
    dfs=Counter(q for v in fit for q in v)
    def v(x):
        h={k:math.log(1+c)*(1+math.log((1+len(train))/(1+dfs[k]))) for k,c in x.items()}
        n=math.sqrt(math.fsum(z*z for z in h.values()))
        return {k:z/n for k,z in h.items()}
    candidates=[v(q) for q in fit]
    result=[]
    for item in requests:
        u=v(terms(item['text']))
        scores=[math.fsum(a*z.get(k,0) for k,a in u.items()) for z in candidates]
        result.append([train[i] for i in sorted(range(len(train)),key=lambda j:(-scores[j],train[j]['case']))[:4]])
    return result


def group_requests(queries):
    parts=[]
    seen=set()
    group=[]
    for key,row in queries.items():
        pieces={tuple(row[:j+1]) for j in range(len(row))}
        if group and (len(group)>=16 or len(seen|pieces)>825):
            parts.append(group);seen=set();group=[]
        group.append(key)
        seen.update(pieces)
    if group:parts.append(group)
    return parts


def prompts(tok,staged):
    train,dev=staged['fit'],staged['dev']
    hits=retrieve(train,dev)
    plain={}
    demos={}
    selected={}
    for x,neighbors in zip(dev,hits,strict=True):
        name=x['case']
        need(x['ids']==tok.encode(prompt(x['text'])).ids,'original')
        text=HEADER
        # Put the nearest example next to the test query.
        for r in reversed(neighbors):
            text+=USER+r['text']+END+MODEL+r['target']+END
        text+=USER+x['text']+END+MODEL
        plain[name]=x['ids']
        demos[name]=tok.encode(text).ids
        selected[name]=[r['case'] for r in reversed(neighbors)]
        need(len(demos[name])+LIMIT<=512 and demos[name].count(STOP)==11,'examples')
    return {'base':plain,'examples':demos},selected


def layout(tok,staged):
    groups,demos=prompts(tok,staged)
    dist={}
    for tag,rows in groups.items():
        info=[]
        for group in group_requests(rows):
            ordered=sorted(group,key=lambda k:(len(rows[k]),k))
            seqs=[rows[k] for k in ordered]
            unique=len({tuple(x[:j+1]) for x in seqs for j in range(len(x))})
            need(unique<=825 and len(group)<=16,'shape')
            info.append(dict(keys=ordered,stored=pin(seqs),prefix=sum(map(len,seqs)),nodes=unique))
        dist[tag]=info
    order={}
    for phase in range(4):
        cases=sorted(staged['fit'],key=lambda x:digest('IW12/gen/'+str(phase)+'/'+x['case']))
        charges=[]
        for i in range(0,len(cases),8):
            batch=cases[i:i+8]
            seqs=[q['ids']+q['goal'][:-1] for q in batch]
            n=sum(len(q['goal']) for q in batch)
            size=len({tuple(x[:j+1]) for x in seqs for j in range(len(x))})
            need(sum(map(len,seqs))<=900 and max(map(len,seqs))<=512 and n<=512,'fit')
            charges.append(dict(keys=[z['case'] for z in batch],n=n,nodes=size))
        order[str(phase)]=charges
    return dict(inputs=pin(staged),ranks=list(RANKS),demo_ids=demos,requests=dist,fit=order)


def outside(directory,ix):
    q=read(directory/'features.json')
    need(q['inputs']==ix['inputs'] and q['start']==q['end'],'fixed model')
    for split,records in ix['cases'].items():
        batch=q['batches'][split]
        labels=batch['calls']
        need([p['case'] for p in records]==[k for b in batch['batches'] for k in b['keys']],'prompt coverage')
        need(sum(1+len(v) for v in labels.values())==batch['shape'][0]==sum(b['positions'] for b in batch['batches']),'positions')
        need(batch['raw']==math.prod(batch['shape'])*4,'cache')
        for r in records:
            ls=labels[r['case']]
            need(ls==sorted(set(ls)) and 0<ls[0]<r['prefix'] and ls[-1]<r['prefix']-1,'offset')
    results={}
    names=['words-words',*ORDERS]
    for name in names:
        meta=read(directory/(name+'.json'))
        report=read(directory/(name+'-score.json'))
        result=report['results']
        need(report['sha']==meta['sha'] and meta['name']==report['arm']==name,'record')
        summary=verify_items(ix,result)
        need(summary==report['metrics'] and report['outside_veto']==(summary['exact']>=64),'score')
        if name!='words-words':
            need((meta['extraction']==q['elapsed'])==('features' in name),'costs')
            size=sum(meta['tagger']['bytes'].values())+sum(meta['action']['bytes'].values())
            if name.endswith('-typed'):size+=meta['tagger']['schema_bytes']
            need(size==meta['bytes'],'cost')
            results[name]=dict(**summary,size=size,features=meta['extraction'],compute=meta['seconds'])
    need(read(directory/'words-words.json')['sha']==read(directory/'words-words-free.json')['sha'],'lexical replay')
    return dict(arms=results,eligible=max(x['exact'] for x in results.values())<64,
                strongest=max(x['exact'] for x in results.values()),whole=q['start'],inputs=q['inputs'])


def verify_items(ix,items):
    records=ix['cases']['dev']
    need(set(items)=={q['case'] for q in records} and len(items)==128,'coverage')
    totals=Counter()
    for x in records:
        z=items[x['case']]
        need(1<=z['n']<=LIMIT and (z['ended'] or z['n']==LIMIT),'termination')
        need(x['slots']==[t[0] for t in z['expected']],'labels')
        ended=z['ended']
        valid=z['valid']
        act=ended and z['title']==digest(x['action'])
        val=valid and z['observed']==z['expected']
        wanted=dict(ended=ended,valid=valid,literal=ended and z['surface']==x['answer'],exact=act and val,action=act,arguments=val)
        need(valid==bool(z['observed']) and (not valid or ended),'valid')
        need((ended and z['normalized']==x['answer'])==wanted['exact'],'independent canonical score')
        for k,v in wanted.items():
            need(type(z[k]) is bool and z[k]==v,'indicator')
            totals[k]+=v
    return dict(totals)


if __name__=='__main__':
    if sys.argv[1]=='--layout':
        from tokenizers import Tokenizer
        need(digest(Path(sys.argv[2]).read_bytes())==TK,'tokenizer')
        result=layout(Tokenizer.from_file(sys.argv[2]),load(sys.argv[3],sys.argv[4]))
    elif sys.argv[1]=='--veto':
        result=outside(Path(sys.argv[2]),read(sys.argv[3]))
    else:raise ValueError('usage')
    print(json.dumps(result,indent=1,sort_keys=True))
