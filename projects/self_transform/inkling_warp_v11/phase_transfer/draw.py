"""One independent user-level split. Never release individual request strings or IDs."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import unicodedata
from urllib.request import urlopen


ADDRESS=('https://raw.githubusercontent.com/xliuhw/NLU-Evaluation-Data/'
         'f6071b496b17d71e6eb43f543af0707f4ff30557/'
         'AnnotatedData/NLU-Data-Home-Domain-Annotated-All.csv')
PIN='5f6dbf6d38fc111217924945ac59c554e0b926d5aa836ecdd0d089d2ca48e1d9'
PARTS=('fit','select','assess')
COUNTS=(8,4,16)
K=56
BASE='PT01-HOME-v1/'


def require(ok):
    if not ok:
        raise ValueError('wrong source or split')


def digest(txt):
    return sha256(txt if isinstance(txt,bytes) else txt.encode('utf8')).hexdigest()


def folded(t):
    return ''.join(c for c in unicodedata.normalize('NFKC',t).casefold() if c.isalnum())


def read(raw):
    require(digest(raw)==PIN)
    a=list(csv.DictReader(io.StringIO(raw.decode()),delimiter=';'))
    require(len(a)==25716)
    return a


def arm(user):
    j=int(digest(BASE+user),16)%10
    return 0 if j<4 else 1 if j<6 else 2


def report(rows):
    return digest(json.dumps(rows,separators=(',',':'),ensure_ascii=False))


def panels(a):
    old=Counter(folded(q['answer_normalised']) for q in a)
    buckets={}
    users=[set() for _ in PARTS]
    total=0
    for i,q in enumerate(a):
        t=q['answer_normalised']
        u=q['userid']
        k=folded(t)
        if (q['status']!='null' or not u.strip() or not (0<len(t)<=240)
                or old[k]!=1 or '<|' in t or not k):
            continue
        total+=1
        z=arm(u)
        users[z].add(u)
        label=q['scenario']+'_'+q['intent']
        buckets.setdefault(label,[[] for _ in PARTS])[z].append(i)
    require(total==19463 and len(buckets)==60)
    require([len(q) for q in users]==[263,133,288])
    eligible=[label for label,ls in buckets.items() if all(len(group)>=n for group,n in zip(ls,COUNTS))]
    eligible.sort(key=lambda label:digest(BASE+'desk/'+label))
    require(len(eligible)==K)
    def label_order(i):
        return digest(BASE+'take/'+str(i)+'/'+a[i]['answer_normalised'])
    def shuffle(t):
        return digest(BASE+'show/'+str(t[0]))
    sets={};hashes={}
    used=set()
    for z,part in enumerate(PARTS):
        stream=[]
        people=set()
        assigned={}
        for j,label in enumerate(eligible):
            take=sorted(buckets[label][z],key=label_order)[:COUNTS[z]]
            for i in take:
                q=a[i]
                text=q['answer_normalised']
                user=q['userid']
                require(user not in used)
                people.add(user)
                stream.append((i,j,text,user))
        stream.sort(key=shuffle)
        used.update(people)
        require(len(stream)==K*COUNTS[z])
        sets[part]=[(i,j,t,assigned.setdefault(w,len(assigned))) for i,j,t,w in stream]
        hashes[part]=dict(n=len(stream),people=len(people),input=report([[i,t] for i,_,t,_ in stream]),
                          labels=report([[i,j,g] for i,j,_,g in sets[part]]))
    return sets,dict(source=PIN,classes=K,assign=report(eligible),splits=hashes)


def load(path=None):
    if path is None:
        with urlopen(ADDRESS,timeout=45) as f:
            raw=f.read()
    else:
        raw=Path(path).read_bytes()
    return panels(read(raw))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('file',type=Path,nargs='?')
    a=p.parse_args()
    _,data=load(a.file)
    print(json.dumps(data,sort_keys=True,indent=1))
