"""Make an author-independent order. Split the file for the worker from later grading."""
from hashlib import sha256
from pathlib import Path
from collections import Counter
import json,sys,re

PREFIX='paired-owner-v1/'
FAMILIES=[f'p{k:02}' for k in range(1,21)]
IDS=[f'{j}-{k:02}' for j in FAMILIES for k in range(1,25)]


def canonical(data):
    return (json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'),sort_keys=True)+'\n').encode()


def digest(b):
    return sha256(b).hexdigest()


def unique(pairs):
    out=dict(pairs)
    assert len(out)==len(pairs)
    return out


def read(p):
    return json.loads(p.read_bytes(),object_pairs_hook=unique)


def save(p,data):
    b=canonical(data)
    with p.open('xb') as f:f.write(b)
    return digest(b)


def ids():
    def order(group):
        return lambda name:digest((PREFIX+group+'/'+name).encode())
    groups={k:sorted((i for i in IDS if i.startswith(k+'-')),key=order('items')) for k in FAMILIES}
    sequence=[groups[j][r] for r in range(24) for j in sorted(FAMILIES,key=order(f'jobs/{r}'))]
    assert sorted(sequence)==sorted(IDS)
    for r in range(24):
        assert set(v[:3] for v in sequence[20*r:20*(r+1)])==set(FAMILIES)
    return sequence


def check_text(s):
    assert isinstance(s,str) and s and s.strip()==s and len(s)<=500
    assert '<|' not in s and not re.search(r'[\x00-\x1F\x7f-\x9f\u202a-\u202e\u2066-\u2069]',s)
    return s


def dataset(path):
    roles=read(path/'jobs.json')
    assert sorted(r['id'] for r in roles)==FAMILIES
    for r in roles:
        assert set(r)=={'id','title','question'}
        check_text(r['title'])
        check_text(r['question'])
    assert len({r['title'] for r in roles})==len(FAMILIES)
    content=read(path/'items.json')
    assert sorted(c['id'] for c in content)==IDS
    for c in content:
        assert set(c)=={'job','id','text'} and c['id'].startswith(c['job']+'-') and c['job'] in FAMILIES
        check_text(c['text'])
    assert len({c['text'].casefold() for c in content})==len(IDS)
    return {j['id']:j for j in roles},{c['id']:c for c in content}


def key(data):
    assert sorted(data)==IDS and set(data.values())<={'00','01','10','11'}
    return data


def check_balance(labels):
    report={}
    for j in FAMILIES:
        vals=[labels[k] for k in IDS if k[:3]==j]
        assert len(vals)==24
        n=sum(v[0]!=v[1] for v in vals)
        assert 7<=n<24,j
        assert all(6<=sum(v[q]=='1' for v in vals)<=18 for q in (0,1)),j
        report[j]=Counter(vals)
    assert sum(bool(c['01'] and c['10']) for c in report.values())>=10
    return report


def split(source,label_file,root):
    roles,content=dataset(source)
    labels=key(read(label_file))
    report=check_balance(labels)
    ordered=ids()
    pairs=[dict(content[k],after=labels[k]) for k in ordered[:320]]+[content[k] for k in ordered[320:]]
    out={'jobs':roles,'items':pairs}
    assert all(('after' in e)==(i<320) for i,e in enumerate(pairs))
    root.mkdir()
    save(root/'queue.json',out)
    save(root/'later.json',{k:labels[k] for k in ordered[320:]})
    save(root/'feedback.json',{'jobs':roles,'items':pairs[:320]})
    save(root/'counts.json',report)
    for p in sorted(root.iterdir()):print(p.name,p.stat().st_size,digest(p.read_bytes()))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    if len(sys.argv)==1:print(digest(canonical(ids())))
    else:split(*map(Path,sys.argv[1:]))
