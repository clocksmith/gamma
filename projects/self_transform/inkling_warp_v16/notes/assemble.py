"""Assemble checked private workers from the recorded unmodified cache baseline."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tarfile

HERE=Path(__file__).resolve().parent
TAG='803bf4128358a9d88fcc44c42763e824dabbf0cf81248b399b6dc59f73259e82'
GUARD='af245c1fbd050cf064ddff99be3b52310e490242970902cf65c3a2a25a9fd3b9'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def assembly(base,dest,packets,trial,code):
    if not __debug__:raise RuntimeError('enable assertions')
    assert code.is_file() and len(packets)==2
    src=base/'worker/doppler'
    guard=(base/'guard.mjs').read_bytes()
    claim=(src/'closure.sha256').read_bytes()
    assert sha(guard)==GUARD and sha(claim)==TAG
    dest.mkdir(exist_ok=False,parents=True)
    target=dest/'worker/doppler'
    dest.joinpath('inputs.json').write_bytes(packets[int(not trial)])
    dest.joinpath('guard.mjs').write_bytes(guard)
    names={}
    for line in claim.decode().splitlines():
        digest,name=line.split('  ')
        assert name not in names and '..' not in Path(name).parts and not Path(name).is_absolute()
        b=(src/name).read_bytes()
        assert sha(b)==digest
        if name=='study.mjs':
            s=b.decode()
            old=next(v for v in s.splitlines() if v.startswith('assert.equal(sha(input),'))
            s=s.replace(old,'assert.equal(sha(input),'+json.dumps(list(map(sha,packets)))+'[Number(sequence)]);')
            b=s.replace('run_name=job_stream','run_name=learn_notes').replace('eval_dataset_paths=job_stream','eval_dataset_paths=learn_notes').encode()
        if name=='review.mjs':b=code.read_bytes()
        path=target/name
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(b)
        names[name]=sha(b)
    for name in ['study.mjs','review.mjs']:
        subprocess.run(['node','--check',target/name],check=True)
    closure=''.join(f'{d}  {k}\n' for k,d in sorted(names.items())).encode()
    target.joinpath('closure.sha256').write_bytes(closure)
    seq=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    dest.joinpath('transfer.sha256').write_text(''.join(f'{sha((dest/k).read_bytes())}  {k}\n' for k in seq))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as out:
        for x in sorted(dest.rglob('*')):
            if x.is_file():out.add(x,arcname=str(x.relative_to(dest)),recursive=False)
    print(dest.name,len(names),sha(closure),sha((dest/'inputs.json').read_bytes()))


if __name__=='__main__':
    base,p,short,full=map(Path,sys.argv[1:5])
    args=[p.joinpath(k+'.json').read_bytes() for k in ['practice','teach']]
    for trial,dest in [(True,short),(False,full)]:
        assembly(base,dest,args,trial,HERE/'writer.mjs')
