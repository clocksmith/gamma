"""Export three validated records as one inert file. No fit, labels or observations on the receiver."""
from pathlib import Path
from struct import pack
import subprocess
import sys
import json
import tarfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from chronology import packed,digest
from verify import MODEL,FILES
from branch.package import GUARD,replace

PREVIOUS='861296d40ffa8db999b8d53c01211cffc5ca0bc6d15a145fb80cdaa836c443ba'


def text_hash(seq):
    return digest(packed(seq).rstrip(b'\n'))


def lock(p,j):
    g=p['grammar']
    return text_hash([MODEL,p['profile'],p['jobs'][j],p['chat'],p['role'],p['headers'][j],
                    g['parts'],g['end'],g['tokens']['0'],g['tokens']['1']])


def bundle(p,j,items):
    body=b'IKJOB001'+pack('<III',*map(len,items))+bytes.fromhex(lock(p,j))+b''.join(items)
    f=body+bytes.fromhex(digest(body))
    assert len(f)<=40000
    return f,dict(digest=digest(f),bytes=len(f),parts=list(map(digest,items)))


def export(source,run):
    raw=(source/'inputs.json').read_bytes()
    data=json.loads(raw)
    trial=data['mode']=='smoke'
    assert digest(raw)==FILES[0 if trial else 2]
    assert (run/'status').read_text().strip()=='0' and (run/'health').read_text().strip()=='ok'
    rows=list(map(json.loads,(run/'events.jsonl').read_bytes().splitlines()))
    setup=rows[0]
    assert setup['input']==digest(raw) and setup['model']==MODEL and setup['source']==PREVIOUS
    assert setup['backend']=='amd' and rows[-1]['event']=='complete'
    checks=json.loads((run/'audit.json').read_bytes())
    assert checks['attempts']==(8 if trial else 500) and checks['backend']=='amd'
    if not trial:assert checks['matched']['predicted']==500
    feedback=[x for x in rows if x['event']=='feedback' and x['label'] is not None]
    assert len(feedback)==len(data['feedback'])
    last={e['lesson']['job']:e for e in feedback}
    assert len(last)==(2 if trial else 20)
    out={k:data[k] for k in ['chat','role','recall','grammar','profile']}
    out['mode']='smoke' if trial else 'plain'
    out['rounds']=2 if trial else 16
    out['cases']=[{k:q[k] for k in ['job','text','message']} for q in data['cases'][len(feedback):]]
    assert len(out['cases'])==(2 if trial else 160)
    assert set(q['job'] for q in out['cases'][:len(last)])==set(last)
    for k in ['jobs','headers']:out[k]={j:data[k][j] for j in last}
    files={}
    out['approval']={}
    for j,e in sorted(last.items()):
        items=[(run/(j+'.local')).read_bytes()]+[(run/'catalog'/f'{j}-{k}-small.bin').read_bytes() for k in range(2)]
        assert list(map(digest,items))==[e['lesson']['digest'],*e['results']['small']['after']]
        files[j],out['approval'][j]=bundle(out,j,items)
    assert sum(map(len,files.values()))<=400000
    return packed(out),files


def assemble(source,run,dest):
    data,artifacts=export(source,run)
    src=source/'worker/doppler'
    guard=(source/'guard.mjs').read_bytes()
    claim=(src/'closure.sha256').read_bytes()
    assert digest(guard)==GUARD and digest(claim)==PREVIOUS
    dest.mkdir(exist_ok=False,parents=True)
    target=dest/'worker/doppler'
    dest.joinpath('inputs.json').write_bytes(data)
    dest.joinpath('guard.mjs').write_bytes(guard)
    names={}
    def copy(k,b):
        assert k not in names and '..' not in Path(k).parts and not Path(k).is_absolute()
        t=target/k
        t.parent.mkdir(parents=True,exist_ok=True)
        t.write_bytes(b);names[k]=digest(b)
    for line in claim.decode().splitlines():
        h,k=line.split('  ')
        b=(src/k).read_bytes()
        assert digest(b)==h
        if k=='study.mjs':
            s=b.decode()
            old=next(v for v in s.splitlines() if v.startswith('assert.equal(sha(input),'))
            s=replace(s,old,'assert.equal(sha(input),'+json.dumps(digest(data))+');')
            b=replace(s,'run_name=share_history','run_name=transfer_lessons').encode()
        if k=='review.mjs':b=(HERE/'import.mjs').read_bytes()
        copy(k,b)
    copy('skill.mjs',(HERE/'skill.mjs').read_bytes())
    for j,b in sorted(artifacts.items()):
        copy('skills/'+j+'.skill',b)
    for name in ['study.mjs','review.mjs','skill.mjs']:
        subprocess.run(['node','--check',target/name],check=True)
    closure=''.join(f'{d}  {k}\n' for k,d in sorted(names.items())).encode()
    target.joinpath('closure.sha256').write_bytes(closure)
    seq=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    dest.joinpath('transfer.sha256').write_text(''.join(f'{digest((dest/k).read_bytes())}  {k}\n' for k in seq))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as out:
        for x in sorted(dest.rglob('*')):
            if x.is_file():out.add(x,arcname=str(x.relative_to(dest)),recursive=False)
    print(len(artifacts),'jobs',sum(map(len,artifacts.values())),'bytes',digest(closure),digest(data))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    assemble(*map(Path,sys.argv[1:]))
