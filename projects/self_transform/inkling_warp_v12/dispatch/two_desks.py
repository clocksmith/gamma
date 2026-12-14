"""Public training records for a prospective two-instruction dispatcher."""
from __future__ import annotations
from pathlib import Path
from collections import Counter
import json,hashlib,unicodedata,sys
SOURCES={'train':'e54fe8f5d6454a158cf26135d588ebee73cc4c28b37ba78131d6e65ab1d16e92',
         'val':'a76479332bd85f120290bf988d917c123987cc0ed1fd1b1aca8c779e80b133cd'}
TOKENIZER='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
ALPHABET='ABCDEFGHIJKLMNOPQRSTUVWXYZ012345'
CODES=tuple(range(32,58))+tuple(range(15,21))
NL=198
EOS=200010
INTENTS="""alarm application_status calculator calories cancel_reservation credit_score current_location date
directions exchange_rate food_last gas ingredients_list insurance jump_start last_maintenance
lost_luggage make_call meal_suggestion next_holiday next_song order_checks play_music pto_balance
recipe restaurant_reviews share_location smart_home spending_history sync_device tell_joke tire_change""".split()
COUNTS={'fit':8,'dev':4,'fresh':6}
PROMPT=('Route the two customer requests separately in order. '
        'Reply with one desk code per line. Use A through Z or 0 through 5. No other text.')
START='<|message_system|><|content_text|>'+PROMPT+'<|end_message|>'
SETTING='<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
USER='<|message_user|><|content_text|>'
MODEL='<|end_message|><|message_model|><|content_text|>'


def need(x,why):
    if not x:raise ValueError(why)


def digest(raw):
    if isinstance(raw,str):raw=raw.encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


def pin(record):
    return digest(json.dumps(record,sort_keys=True,separators=(',',':')))


def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKC',text).casefold() if c.isalnum())


def load(filename,split='train'):
    raw=Path(filename).read_bytes()
    need(digest(raw)==SOURCES[split],'source mismatch')
    return json.loads(raw)


def prompt(a,b):
    return START+SETTING+USER+'1. '+a+'\n2. '+b+MODEL


def build(data,tok):
    need(len(set(INTENTS))==len(CODES)==32,'desks')
    for j,a in enumerate(ALPHABET):
        for i,b in enumerate(ALPHABET):
            need(tok.encode(a+'\n'+b+'<|end_message|>').ids==[CODES[j],NL,CODES[i],EOS],'codes')
    order=sorted(INTENTS,key=lambda x:digest('inside-32/class/'+x))
    counts=Counter(norm(q) for q,_ in data)
    choose={}
    for c in order:
        ids=[i for i,(q,z) in enumerate(data) if z==c and counts[norm(q)]==1]
        choose[c]=sorted(ids,key=lambda i:digest('inside-32/request/'+str(i)))
        need(len(ids)>=2*sum(COUNTS.values()),'sample')
    # Cyclic perfect matchings over a separate permutation of desks. A new
    # edge has two distinct words and neither order occurred at any earlier stage.
    labels=sorted(range(32),key=lambda k:digest('inside-32/slot/'+str(k)))
    offsets=sorted(range(1,16),key=lambda v:digest('inside-32/edge/'+str(v)))
    sources=set()
    edges=set()
    earlier=set()
    at=0
    result={}
    for part,times in COUNTS.items():
        earlier.update(edges)
        panel=[]
        for repeat in range(times):
            # Put an edge and its reversal in the same partition.
            shift=offsets[at//2] if at%2==0 else 32-offsets[at//2]
            for t in range(32):
                u,v=labels[t],labels[(t+shift)%32]
                ix=choose[order[u]][2*at]
                jx=choose[order[v]][2*at+1]
                x,y=data[ix][0],data[jx][0]
                need(ix!=jx and {ix,jx}.isdisjoint(sources),'disjoint requests')
                need(u!=v and (u,v) not in edges,'new command')
                need((v,u) not in earlier,'reversed pair')
                edges.add((u,v));sources.update((ix,jx))
                raw=prompt(x,y)
                q=tok.encode(raw).ids
                need(q[-1]==tok.encode(MODEL).ids[-1] and len(q)+4<=512,'context')
                panel.append(dict(key=f'{part}-{ix}-{jx}',source=[ix,jx],ids=q,labels=[u,v],n=len(q),
                                  words=[digest(x),digest(y)],prefix=digest(raw)))
            at+=1
        for j in (0,1):need(Counter(r['labels'][j] for r in panel)==Counter({k:times for k in range(32)}),'balance')
        result[part]=sorted(panel,key=lambda z:digest('inside-32/order/'+z['key']))
    return order,result


def redact(cases):
    return [{k:v for k,v in r.items() if k!='ids'} for r in cases]


def groups(examples):
    group=[]
    prefixes=set()
    for example in examples:
        values=example['ids']+[CODES[example['labels'][0]],NL]
        parts={tuple(values[:j+1]) for j in range(len(values))}
        if group and (len(prefixes|parts)>820 or len(group)>=16):
            yield group
            group=[];prefixes=set()
        group.append(example)
        prefixes.update(parts)
    if group:yield group


def public(order,result):
    exposed={key:redact(result[key]) for key in ('fit','dev')}
    return dict(input_sha=pin({k:result[k] for k in exposed}),sources={'train':SOURCES['train']},tokenizer=TOKENIZER,alphabet=ALPHABET,
                codes=list(CODES),labels=order,prompt=PROMPT,panel=exposed,
                sealed=dict(count=len(result['fresh']),digest=pin(result['fresh'])),
                chunks={k:[len(batch) for batch in groups(result[k])] for k in exposed})


def fetch(file,lock):
    rows=json.loads(Path(file).read_bytes())
    public=json.loads(Path(lock).read_bytes())
    need(sorted(rows)==['dev','fit'] and pin(rows)==public['input_sha'] and
         {k:redact(v) for k,v in rows.items()}==public['panel'],'input mismatch')
    return rows


if __name__=='__main__':
    from tokenizers import Tokenizer
    need(digest(Path(sys.argv[2]).read_bytes())==TOKENIZER,'tokenizer')
    vocab=Tokenizer.from_file(sys.argv[2])
    labels,rows=build(load(sys.argv[1]),vocab)
    if len(sys.argv)==4:
        payload={k:rows[k] for k in ('fit','dev')}
        Path(sys.argv[3]).write_text(json.dumps(payload,sort_keys=True)+'\n')
    print(json.dumps(public(labels,rows),indent=1,sort_keys=True))
