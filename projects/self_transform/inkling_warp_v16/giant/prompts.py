"""Render the same open work queue for the larger local model, without a scoring key."""
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

TOKEN='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
FILE='c2022d211cfa192dfed4480ebd0fbfd4f9de709da19e660f1d110c323687987e'
THINK='<think>\n\n</think>\n\n'
BEGIN='<|im_start|>'
FINISH='<|im_end|>\n'
USER=BEGIN+'user\n'
ASSIST=BEGIN+'assistant\n'
SYS=BEGIN+'system\n'


def compact(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()


def stamp(data):
    return sha256(data).hexdigest()


def render(task,tokenizer):
    from tokenizers import Tokenizer
    assert stamp(tokenizer.read_bytes())==TOKEN
    raw=task.read_bytes()
    assert stamp(raw)==FILE
    data=json.loads(raw)
    tok=Tokenizer.from_file(str(tokenizer))
    def text(ids):return tok.decode(ids,skip_special_tokens=False)
    def chat(ids):
        s=text(ids)
        parts=re.findall(r'<\|message_(system|model|user)\|><\|content_text\|>(.*?)<\|end_message\|>',s,re.S)
        assert ''.join(f'<|message_{k}|><|content_text|>{m}<|end_message|>' for k,m in parts)==s
        assert all('<|' not in m for _,m in parts)
        return parts
    def body(v):return ''.join({'model':ASSIST,'user':USER,'system':SYS}[k]+s+FINISH for k,s in v)
    history=chat(data['chat'])
    role=chat(data['role'])
    assert role[-1]==history[1]==('system','Thinking effort level: 0')
    root=body([history[0]]+history[2:])
    instructions=body(role[:-1])
    jobs={j:body(chat(v)) for j,v in data['headers'].items()}
    items=[]
    for i,q in enumerate(data['cases']):
        x=chat(q['message'])
        assert len(x)==1 and x[0][0]=='user' and q['text'].endswith(x[0][1])
        items.append([q['job'],body(x)])
    return dict(model_input=FILE,chat=root,role=instructions,jobs=jobs,items=items,feedback=data['feedback'])


def request(book,index,arm,limit=320):
    job,msg=book['items'][index]
    assert arm in ('plain','examples')
    root=book['chat']+book['role']+book['jobs'][job]
    used=[]
    if arm=='examples':
        for i,(key,q) in enumerate(book['items'][:min(limit,index)]):
            if key!=job:continue
            a,b=[' Yes' if v=='1' else ' No' for v in book['feedback'][i]]
            root+=q+ASSIST+'1.'+a+'\n2.'+b+FINISH
            used.append(i)
    return root+msg+ASSIST+THINK+'1.',used


def schedule(book,trial):
    if trial:
        # All smoke cases are part of the feedback region. Use no unavailable examples.
        yield from [(20,'plain'),(20,'examples'),(319,'examples'),(319,'plain')]
        return
    for i in range(320,480):
        order=('plain','examples') if i%2 else ('examples','plain')
        for arm in order:
            yield i,arm


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    out=Path(sys.argv[3])
    book=render(Path(sys.argv[1]),Path(sys.argv[2]))
    assert len(book['items'])==480 and len(book['feedback'])==320
    for i,arm in schedule(book,False):
        msg,indices=request(book,i,arm)
        assert len(indices)==(16 if arm=='examples' else 0) and len(msg)<40000
        assert all(k<320 for k in indices)
    data=compact(book)
    with out.open('xb') as f: f.write(data)
    print(len(data),stamp(data))
