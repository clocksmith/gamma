"""Build a frozen 160-request job-switch comparison from known user feedback or a writer receipt."""
from pathlib import Path
import argparse
import sys
import json
import subprocess
import tarfile

from assemble import TAG,GUARD,sha,HERE
from check_writer import inspect,PIN
from teach import writer
from tokenizers import Tokenizer
from inputs import SYS,END,USER,TOKENIZER
from chronology import packed
from verify import FILES

PAGES='861296d40ffa8db999b8d53c01211cffc5ca0bc6d15a145fb80cdaa836c443ba'


def reminder(notes,job):
    card=notes['advice'][job]
    sentences=[]
    for field,fragment in enumerate(card['conditions']):
        if fragment.strip():
            x=f'{field+1}. Say Yes if '+fragment.strip()
            assert '\n' not in x and '<|' not in x
            sentences.append(x)
    return 'My saved decision guide for these questions\n'+'\n'.join(sentences)


def service(full,arm,tokenizer,notes=None,trial=False):
    assert sha(full)==FILES[2]
    raw=json.loads(full)
    rows=raw['cases'];answers=raw['feedback']
    labels=list(sorted(raw['jobs']))
    assert len(answers)==320 and len(labels)==20
    if trial:labels=labels[:2]
    g=raw['grammar']
    first,second=g['parts']
    v=g['tokens']
    def demo(i):
        a,b=answers[i]
        return rows[i]['message']+first+[v[a]]+second+[v[b]]+g['end']
    assert sha(tokenizer.read_bytes())==TOKENIZER
    vocab=Tokenizer.from_file(str(tokenizer))
    def user(text):
        s=USER+text+END
        t=vocab.encode(s,add_special_tokens=False).ids
        assert vocab.decode(t,skip_special_tokens=False)==s
        assert t[:2]==[200000,200004] and t[-1]==200010 and all(0<=x<200000 for x in t[2:-1])
        return t
    work={};origin={}
    for j in labels:
        indices=[i for i,q in enumerate(rows[:320]) if q['job']==j]
        assert len(indices)==16
        if arm=='notes':
            assert notes and len(notes['missing'])<5 and notes['input']==PIN[1]
            origin[j]=notes['advice'][j]['signature']
            work[j]=user(reminder(notes,j))
        else:
            seen=set()
            kept=[]
            for i in indices:
                if arm=='isolated' or (arm=='examples' and answers[i] not in seen):
                    kept.append(i)
                seen.add(answers[i])
            work[j]=[w for i in kept for w in demo(i)]
            origin[j]=kept
        assert 0<len(work[j]) and len(raw['role'])+len(raw['headers'][j])+len(work[j])<=1024
    indices=[next(i for i,q in enumerate(rows[:320]) if q['job']==j) for j in labels] if trial else list(range(320,480))
    questions=[{k:rows[i][k] for k in ['message','job','text']} for i in indices]
    assert len(set(q['job'] for q in questions[:len(labels)]))==len(labels)
    return dict(mode='smoke' if trial else 'plain',arm=arm,chat=raw['chat'],recall=raw['recall'],
                grammar=g,role=raw['role'],headers={j:raw['headers'][j] for j in labels},
                cases=questions,work=work,origin=origin)


def build(arm,dir_,packets,trial,output):
    assert arm in ['examples','isolated','notes']
    scoped=arm=='isolated'
    folder=dir_/'worker/doppler'
    guard=(dir_/'guard.mjs').read_bytes()
    assert sha(guard)==GUARD
    manifest=(folder/'closure.sha256').read_bytes()
    assert sha(manifest)==(TAG if scoped else PAGES)
    output.mkdir(parents=True,exist_ok=False)
    (output/'guard.mjs').write_bytes(guard)
    (output/'inputs.json').write_bytes(packets[0 if trial else 1])
    worker=output/'worker/doppler'
    files={}
    for row in manifest.decode().splitlines():
        h,k=row.split('  ')
        assert k not in files and '..' not in Path(k).parts and not Path(k).is_absolute()
        b=(folder/k).read_bytes();assert sha(b)==h
        if k=='review.mjs':b=(HERE/'consult.mjs').read_bytes()
        if k=='study.mjs':
            s=b.decode()
            old=next(v for v in s.splitlines() if v.startswith('assert.equal(sha(input),'))
            s=s.replace(old,'assert.equal(sha(input),'+json.dumps(list(map(sha,packets)))+'[Number(sequence)]);')
            s=s.replace('run_name=job_stream','run_name=serve_notes').replace('run_name=share_history','run_name=serve_notes')
            s=s.replace('eval_dataset_paths=job_stream','eval_dataset_paths=serve_notes')
            b=s.encode()
        p=worker/k
        p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(b)
        files[k]=sha(b)
    for name in ['study.mjs','review.mjs']:
        subprocess.run(['node','--check',worker/name],check=True)
    record=''.join(f'{h}  {k}\n' for k,h in sorted(files.items())).encode()
    worker.joinpath('closure.sha256').write_bytes(record)
    names=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    output.joinpath('transfer.sha256').write_text(''.join(f'{sha((output/x).read_bytes())}  {x}\n' for x in names))
    with tarfile.open(output.with_suffix('.tgz'),'x:gz',compresslevel=2) as out:
        for x in sorted(output.rglob('*')):
            if x.is_file():out.add(x,arcname=str(x.relative_to(output)),recursive=False)
    print(output.name,len(files),sha(record),sha((output/'inputs.json').read_bytes()))


if __name__=='__main__':
    if not __debug__:raise SystemExit("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument('arm',choices=['isolated','examples','notes'])
    for k in ('cache','branch','tokenizer','short','full'):parser.add_argument(k,type=Path)
    parser.add_argument('--writer',nargs=2,type=Path)
    parser.add_argument('--public',action='store_true')
    a=parser.parse_args()
    feedback=a.cache/'inputs.json'
    notes=None
    if a.arm=='notes':
        assert a.writer and packed(writer(feedback,a.tokenizer))==a.writer[1].read_bytes()
        notes=inspect(*a.writer,a.tokenizer,original=not a.public)
    else:assert not a.writer
    packets=[packed(service(feedback.read_bytes(),a.arm,a.tokenizer,notes,trial)) for trial in [True,False]]
    for trial,dest in [(True,a.short),(False,a.full)]:
        build(a.arm,a.cache if a.arm=='isolated' else a.branch,packets,trial,dest)
