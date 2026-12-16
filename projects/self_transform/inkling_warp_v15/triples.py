"""Build public diagnostic questions on Mars. Send only the question file to Jupiter."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

KEEP='ec02a4bbdeaca10616f42c6fdf00b0f52534a8901122f6ef39671a7b2c357cea'
TITLE='For each of the following three questions, answer YES or NO. Give just the three answers in order, separated by spaces.'


def questions(raw):
    if sha256(raw).hexdigest()!=KEEP:raise ValueError('factual inputs')
    src=json.loads(raw)
    assert len(src)==16
    for i in range(16):
        a=[src[(i+j)%16] for j in (0,5,10)]
        yield f'known{i:02}',[x['text'] for x in a],[x['gold']=='YES' for x in a]
    # Four orders, all eight allocations of truth values in each order.
    for i in range(32):
        a=7+3*i%25
        b=2+i%9
        n=(a+b)+(0 if i&1 else 1 if i&2 else -1)
        # Rotate both the names and which direction we ask about.
        who=['Mia','Leo','Jae','Bea','Kai','Ana','Ari','Jo']*2
        u,v,w=who[i%8:i%8+3]
        x,y=(u,w) if i&2 else (w,u)
        word='apple lemon tulip robin north viola cedar panda bread flame river glass ocean beach smile lunch plant light stone aptly mouse heart novel steam zebra title clock quick brown folds world magic'.split()[i]
        j=1+i%4
        ch=word[j] if i&4 else chr(97+(ord(word[j])-97+7)%26)
        tests=[(f'Is {a} plus {b} equal to {n}?',a+b==n),
               (f'{u} finished before {v}. {v} finished before {w}. Did {x} finish before {y}?',x==u),
               (f"In the word '{word}', is letter number {j+1} from the left '{ch}'?",word[j]==ch)]
        order=((0,1,2),(2,0,1),(1,2,0),(2,1,0))[i//8]
        yield f'new{i:02}',[tests[k][0] for k in order],[tests[k][1] for k in order]


def assemble(raw):
    rows={}
    answers={}
    for k,text,correct in questions(raw):
        rows[k]=TITLE+'\n'+'\n'.join(str(i+1)+'. '+v for i,v in enumerate(text))
        answers[k]=[('YES' if y else 'NO') for y in correct]
    assert len(set(rows.values()))==48
    for i in range(0,32,8):
        assert len({tuple(answers[f'new{j:02}']) for j in range(i,i+8)})==8
    return json.dumps(rows,sort_keys=True,indent=1)+'\n',answers


def parse(text,ended):
    if ended and re.fullmatch(r'(?:YES|NO)(?:\s+(?:YES|NO)){2}',text.strip(),flags=re.I):
        return text.upper().split()
    return []


def write(raw):
    prompts,targets=assemble(raw)
    for file,data in [('triples.inputs',prompts),('triples.targets',json.dumps(targets,sort_keys=True)+'\n')]:
        with Path(file).open('x') as f:f.write(data)
        print(sha256(data.encode()).hexdigest(),file)


if __name__=='__main__':
    write(sys.stdin.buffer.read())
