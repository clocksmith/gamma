"""Map the same confirmed history to a larger peer's native control tokens."""
import json,re,sys
from hashlib import sha256
from pathlib import Path
TOKEN='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
FILE='d6283a827fa40fd0393a480df01a98b4415696fb1d96898d78ae91ad34d0def5'
THINK='<think>\n\n</think>\n\n'
END='<|im_end|>\n'
OPEN={k:'<|im_start|>'+('assistant' if k=='model' else k)+'\n'for k in ['system','user','model']}
WORDS={'00':' None','10':' A','01':' B','11':' Both'}
ARMS=['plain','together','set','A','B','retrieve']


def compact(v):
    return (json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True)+'\n').encode()


def stamp(b):
    return sha256(b).hexdigest()


def render(path,token):
    from tokenizers import Tokenizer
    assert stamp(token.read_bytes())==TOKEN
    assert stamp(path.read_bytes())==FILE
    data=json.loads(path.read_bytes())
    assert data['mode']=='together' and not data['toy']
    tokenizer=Tokenizer.from_file(str(token))
    def split(ids):
        t=tokenizer.decode(ids,skip_special_tokens=False)
        parts=re.findall(r'<\|message_(system|model|user)\|><\|content_text\|>(.*?)<\|end_message\|>',t,re.S)
        assert t==''.join(f'<|message_{a}|><|content_text|>{b}<|end_message|>'for a,b in parts)
        assert all('<|' not in s for a,s in parts)
        return parts
    def body(xs):return ''.join(OPEN[k]+s+END for k,s in xs)
    hist=split(data['chat'])
    role=split(data['role'])
    assert role[-1]==hist[1]==('system','Thinking effort level: 0')
    items=[]
    for i,v in enumerate(data['cases']):
        assert v['i']==i and split(v['message'])==[('user',v['text'])]
        items.append([v['job'],body(split(v['message'])),v['id'],v['near']])
    jobs={j:{m:body(split(ids)) for m,ids in modes.items()}for j,modes in data['headers'].items()}
    return dict(source=FILE,chat=body([hist[0]]+hist[2:]),role=body(role[:-1]),
                jobs=jobs,items=items,feedback=data['feedback'])


def style(arm):
    assert arm in ARMS
    return 'alone' if arm in ('A','B') else 'together' if arm=='together' else 'set'


def grammar(arm):
    v='vote ::= " Yes" | " No"\n'
    return {'alone':'root ::= vote\n'+v,'together':'root ::= vote "\\nB:" vote\n'+v,
            'set':'root ::= " None" | " A" | " B" | " Both"\n'}[style(arm)]


def parse_answer(arm,s):
    if style(arm)=='set':return {v:k for k,v in WORDS.items()}.get(s)
    fields=re.fullmatch(' (Yes|No)'+('\nB: (Yes|No)'if arm=='together' else ''),s)
    return ''.join('01'[x=='Yes']for x in fields.groups()) if fields else None


def request(book,index,arm):
    j,msg,_,near=book['items'][index]
    s=style(arm)
    root=book['chat']+book['role']+book['jobs'][j][s]
    start='A:' if s=='together' else 'Answer:'
    all_prior=[i for i in range(min(320,index)) if book['items'][i][0]==j]
    assert len(set(near))==len(near)==min(4,len(all_prior)) and set(near)<=set(all_prior)
    examples=[] if arm=='plain' else near if arm=='retrieve' else all_prior
    for i in examples:
        q=book['items'][i][1]
        a,b=[' Yes' if v=='1' else ' No' for v in book['feedback'][i]]
        v={'together':a+'\nB:'+b,'alone':a if arm=='A' else b,'set':WORDS[book['feedback'][i]]}[s]
        assert parse_answer(arm,v)==(book['feedback'][i]['AB'.index(arm)] if s=='alone' else book['feedback'][i])
        root+=q+OPEN['model']+start+v+END
    return root+msg+OPEN['model']+THINK+start,examples


def schedule(book,trial):
    for i in ([20,319] if trial else range(320,480)):
        a=(i-320)%len(ARMS)
        names=ARMS[a:]+ARMS[:a]
        if (i//6)%2:names.reverse()
        for arm in names:yield i,arm


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    book=render(*map(Path,sys.argv[1:3]))
    assert len(book['items'])==480 and len(book['feedback'])==320
    for trial in (True,False):
        for i,arm in schedule(book,trial):
            s,u=request(book,i,arm)
            assert len(s)<40000 and all(t<min(i,320) for t in u)
            if not trial:assert len(u)=={'plain':0,'retrieve':4}.get(arm,16)
    b=compact(book)
    with Path(sys.argv[3]).open('xb')as f:f.write(b)
    print(len(b),stamp(b))
