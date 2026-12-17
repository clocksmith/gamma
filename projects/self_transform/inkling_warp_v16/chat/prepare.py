"""Make public task files and visible user turns from the original development records."""
from pathlib import Path
import json
import sys
from tokenizers import Tokenizer

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from chronology import packed,digest
from verify import MODEL,FILES
from inputs import USER,END,TOKENIZER,MODEL as ASSISTANT


def lesson(src,j):
    # Recreate the ordinary portable teaching file from just the original feedback.
    words=[16,len(src['headers'][j]),*src['headers'][j]]
    seen=0
    for q,y in zip(src['cases'][:320],src['feedback'],strict=True):
        if q['job']!=j:continue
        assert len(y)==2 and all(m in '01' for m in y)
        words.extend([len(q['message']),int(y,2),*q['message']])
        seen+=1
    assert seen==16
    body=b'JOBS001\0'+bytes.fromhex(MODEL+src['profile']+src['jobs'][j])
    body+=b''.join(x.to_bytes(3,'little') for x in words)
    return body+bytes.fromhex(digest(body))


def packet(raw, tokenizer, practice):
    assert digest(raw)==FILES[2] and digest(tokenizer.read_bytes())==TOKENIZER
    source=json.loads(raw)
    tk=Tokenizer.from_file(str(tokenizer))
    def enc(text):
        ids=tk.encode(text,add_special_tokens=False).ids
        assert tk.decode(ids,skip_special_tokens=False)==text
        return ids
    p={key:source[key] for key in ('chat','role','recall','profile','grammar')}
    names=sorted(source['jobs'])[:2 if practice else 20]
    n=len(names)
    files={j:lesson(source,j) for j in names}
    p['approval']={j:digest(b) for j,b in files.items()}
    p['jobs']={j:source['jobs'][j] for j in names}
    p['headers']={j:source['headers'][j] for j in names}
    p['mode']='smoke' if practice else 'plain'
    start=0 if practice else 320
    picked=[i for i in range(start,len(source['cases'])) if source['cases'][i]['job'] in names][:n*2]
    p['cases']=[{k:source['cases'][i][k] for k in ('job','message','text')} for i in picked]
    assert len(p['cases'])==n*2
    assert all(sorted(x['job'] for x in p['cases'][i:i+n])==names for i in (0,n))
    p['turns']=[]
    groups=[[i] for i in range(n)]+[[i,i+1] for i in range(n,2*n,2)]
    for t,indices in enumerate(groups):
        extra=''
        if t==0:extra='Remember my preferred review layout is compact.\n'
        if t+1==len(groups):extra='Remember I chose blue as my recap heading color.\n'
        text=extra+'\n\n'.join(p['cases'][i]['text'] for i in indices)
        # Present only the requested decisions in the visible chat.
        variants={}
        for x in range(1<<(2*len(indices))):
            key=f'{x:0{2*len(indices)}b}'
            yes=lambda i:'Yes' if key[i]=='1' else 'No'
            replies=[]
            for k,i in enumerate(indices):
                label=p['cases'][i]['text'].splitlines()[0]
                replies.append(f'{label}\n1. {yes(2*k)}\n2. {yes(2*k+1)}')
            variants[key]=enc(ASSISTANT+'\n\n'.join(replies)+END)
        p['turns'].append(dict(indices=indices,text=text,request=enc(USER+text+END),answers=variants))
    p['later']=[]
    for text,options in [('What review layout did I tell you I prefer? Answer with one word, compact or wide.',['compact','wide']),
                         ('What recap heading color did I choose? Answer with one word, green or blue.',['green','blue'])]:
        for option in options:
            ids=enc(option)
            assert len(ids)==1
            p['grammar']['tokens'][option]=ids[0]
        p['later'].append(dict(text=text,ids=enc(USER+text+END+ASSISTANT),options=options))
    length=len(p['chat'])+sum(len(q['request'])+max(map(len,q['answers'].values())) for q in p['turns'])
    assert length+max(len(q['ids']) for q in p['later']+p['recall'])<=8192
    return p,files
