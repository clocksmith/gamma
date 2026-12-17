"""Reverse question identity, numbering, examples and feedback together. Preserve the rest."""
from pathlib import Path
import json
import sys
import tarfile
from zipfile import ZipFile
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[1:1]=[str(ROOT),str(ROOT/'branch')]
from package import INPUT,GUARD,sha,short,replace
from chronology import packed,JOBS
from inputs import title,SYS,END,TOKENIZER
from tokenizers import Tokenizer

DIRECT='f490ae16ee70e59c9ec84ad3ca51e4b094cbf372b054960b729bc658e1e00339'


def swap(d):return dict(d,questions=d['questions'][::-1])


def invert(raw,jobs,t):
    x=json.loads(raw)
    assert packed(x)==raw and x['mode']=='cache'
    assert len(x['cases'])==480 and len(x['feedback'])==320 and len(jobs)==20
    assert all(j['questions'][0]!=j['questions'][1] for j in jobs)
    def apply(jobs):
        h={j['id']:t.encode(SYS+title(j)+END,add_special_tokens=False).ids for j in jobs}
        j={v['id']:sha(packed(v)) for v in jobs}
        assert all(len(v)<112 for v in h.values())
        return h,j,sha(packed([x['role'],x['grammar'],j,TOKENIZER]))
    assert apply(jobs)==(x['headers'],x['jobs'],x['profile'])
    x['headers'],x['jobs'],x['profile']=apply(list(map(swap,jobs)))
    old={v['id']:v for v in jobs}
    for case in x['cases']:
        row=old[case['job']]
        head,sep,body=case['text'].partition('\nItem: ')
        assert sep and head==title(row) and body
        case['text']=title(swap(row))+sep+body
    assert set(x['feedback'])=={'00','10','01','11'}
    x['feedback']=[s[::-1] for s in x['feedback']]
    return packed(x)


def transform(raw,tok):
    jobs=(ROOT/'jobs.json').read_bytes()
    assert sha(jobs)==JOBS and sha(tok.read_bytes())==TOKENIZER and sha(raw)==INPUT
    items=json.loads(jobs)
    t=Tokenizer.from_file(str(tok))
    new=invert(raw,items,t)
    assert invert(new,list(map(swap,items)),t)==raw
    return new


def decision(ref,raw):
    assert sha(raw)==INPUT
    p=json.loads(raw)
    score={name:[0,0,0] for name in p['jobs']}
    with ZipFile(ref) as z:
        log=z.read('events.jsonl')
        assert sha(log)+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
    # Stop at the feedback boundary. No late decisions or truth are needed.
    i=0
    for line in log.splitlines():
        r=json.loads(line)
        if r['event']!='predicted':continue
        assert r['i']==i and not r['repeat'] and r['job']==p['cases'][i]['job']
        a=score[r['job']]
        for f,v in enumerate(p['feedback'][i]):
            a[f]+=int(v!=r['fields'][f]['chosen'])
        a[2]+=1
        i+=1
        if i==320:break
    assert all(a[2]==16 for a in score.values())
    assert [sum(v[k] for v in score.values())for k in [0,1]]==[49,35]
    return packed({j:dict(misses=[a,b],reverse=a>b) for j,(a,b,_) in score.items()})


def build(src,dest,token,mode):
    original=src/'worker/doppler'
    tree=dest/'worker/doppler'
    base=(original/'closure.sha256').read_bytes()
    guard=(src/'guard.mjs').read_bytes()
    assert sha(base)==DIRECT and sha(guard)==GUARD and mode in ('smoke','cache')
    raw=transform((src/'inputs.json').read_bytes(),token)
    pins=[sha(short(raw)),None,sha(raw),None]
    tree.mkdir(exist_ok=False,parents=True)
    (dest/'guard.mjs').write_bytes(guard)
    (dest/'inputs.json').write_bytes(short(raw) if mode=='smoke' else raw)
    names={}
    for line in base.decode().splitlines():
        h,n=line.split('  ')
        assert n not in names and not n.startswith('/') and '..' not in Path(n).parts
        b=(original/n).read_bytes()
        assert sha(b)==h
        if n=='study.mjs':
            s=b.decode()
            pin,=[l for l in s.splitlines() if l.startswith('assert.equal(sha(input),')]
            s=replace(s,pin,'assert.equal(sha(input),'+json.dumps(pins)+'[Number(sequence)]);')
            s=replace(s,'run_name=local_experts','run_name=question_order')
            b=s.encode()
        f=tree/n
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(b)
        names[n]=sha(b)
    assert set(names) and sum(a.split('  ')[0]!=names[a.split('  ')[1]] for a in base.decode().splitlines())==1
    subprocess.run(['node','--check',tree/'study.mjs'],check=True)
    statement=''.join(h+'  '+n+'\n' for n,h in sorted(names.items())).encode()
    (tree/'closure.sha256').write_bytes(statement)
    seq=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    (dest/'transfer.sha256').write_text(''.join(sha((dest/n).read_bytes())+'  '+n+'\n' for n in seq))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as z:
        for f in sorted(dest.rglob('*')):
            if f.is_file():z.add(f,arcname=str(f.relative_to(dest)),recursive=False)
    print(mode,sha(statement),sha((dest/'inputs.json').read_bytes()))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    if sys.argv[1]=='decide':
        report=decision(ROOT/'resident/direct-history.zip',(ROOT/'receipts/queues/cache.json').read_bytes())
        with Path(sys.argv[2]).open('xb') as f:f.write(report)
    else:build(*map(Path,sys.argv[1:4]),sys.argv[4])
