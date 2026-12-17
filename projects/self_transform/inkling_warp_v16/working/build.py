"""Stage the pinned direct worker with private paging only. No change to the model or input."""
from pathlib import Path
from splice import HERE,engine,inject,replace,sha
from package import GUARD,INPUT,short
import sys
import subprocess
import tarfile

BASE='f490ae16ee70e59c9ec84ad3ca51e4b094cbf372b054960b729bc658e1e00339'


def build(src,dest,practice):
    tree=src/'worker/doppler'
    original=(tree/'closure.sha256').read_bytes()
    data=(src/'inputs.json').read_bytes()
    guard=(src/'guard.mjs').read_bytes()
    assert sha(original)==BASE and sha(data)==INPUT and sha(guard)==GUARD
    dest.mkdir(parents=True,exist_ok=False)
    folder=dest/'worker/doppler'
    folder.mkdir(parents=True)
    (dest/'guard.mjs').write_bytes(guard)
    (dest/'inputs.json').write_bytes(short(data) if practice else data)
    names={}
    changed=set()
    for line in original.decode().splitlines():
        h,n=line.split('  ')
        assert n not in names and not n.startswith('/') and '..' not in Path(n).parts
        b=(tree/n).read_bytes()
        assert sha(b)==h
        if n=='review.mjs':b=inject(b.decode()).encode()
        if n=='pages.mjs':b=engine(b)
        if n=='study.mjs':b=replace(b.decode(),'run_name=local_experts','run_name=one_job').encode()
        f=folder/n
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(b)
        names[n]=sha(b)
        if names[n]!=h:
            changed.add(n)
            subprocess.run(['node','--check',f],check=True)
    assert changed=={'pages.mjs','study.mjs','review.mjs'}
    manifest=''.join(f'{h}  {n}\n' for n,h in sorted(names.items())).encode()
    (folder/'closure.sha256').write_bytes(manifest)
    seq=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    (dest/'transfer.sha256').write_text(''.join(f'{sha((dest/p).read_bytes())}  {p}\n' for p in seq))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as z:
        for f in sorted(dest.rglob('*')):
            if f.is_file():z.add(f,arcname=str(f.relative_to(dest)),recursive=False)
    print(dest.name,len(names),sha(manifest))


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    assert sys.argv[3] in ('smoke','cache')
    build(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]=='smoke')
