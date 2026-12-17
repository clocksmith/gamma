"""Patch only the private controller in the frozen local text client."""
from pathlib import Path
import hashlib,sys,subprocess,tarfile
HERE=Path(__file__).resolve().parent
BASE='f966eb98357a0c1aac59be13580f07cd76030922c629f96912141565473d27fe'
CLOSURE='worker/doppler/closure.sha256'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def manifest(old,pin):
    raw=old.read_bytes()
    assert sha(raw)==pin
    for line in raw.decode().splitlines():
        h,p=line.split('  ')
        assert not Path(p).is_absolute() and '..' not in p and 'node_modules' not in p
        b=(old.parent/p).read_bytes()
        assert sha(b)==h
        yield p,b


def one(s,base,change):
    assert s.count(base)==1
    return s.replace(base,change)


def patch(src,inspect):
    src="import {track} from './views.mjs';\n"+src
    src=one(src,'  const {identity,pack,shelf',"""
  const {device,settle}=track(io,"""+str(inspect).lower()+""");
  const {identity,pack,shelf""")
    src=one(src,'encode,probe,signature}=io;','encode,probe,signature}=device;')
    src=one(src,'await restore(current,true);\n      const receipt=',"""const view=await settle(current);
      const receipt=""")
    src=one(src,"log('handled',{...receipt,op:","log('handled',{...receipt,view,op:")
    assert src.count('io,')==2 and 'io.' not in src
    return src


def build(base,out,mode):
    assert mode in ('guard','quick')
    top=dict(manifest(base/'transfer.sha256',BASE))
    nested=dict(manifest(base/CLOSURE,sha(top[CLOSURE])))
    folder=out/Path(CLOSURE).parent
    out.mkdir()
    folder.mkdir(parents=True)
    nested['controller.mjs']=patch(nested['controller.mjs'].decode(),mode=='guard').encode()
    assert 'views.mjs' not in nested
    nested['views.mjs']=(HERE/'views.mjs').read_bytes()
    def write(table,root):
        rows=[]
        for n,b in table.items():
            p=root/n
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(b)
            rows.append(sha(b)+'  '+n+'\n')
        return ''.join(rows).encode()
    top[CLOSURE]=write(nested,folder)
    (out/'transfer.sha256').write_bytes(write(top,out))
    for f in ('views.mjs','controller.mjs'):
        subprocess.run(['node','--check',str(folder/f)],check=True)
    with tarfile.open(out.with_suffix('.tgz'),'x:gz',compresslevel=2) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file():z.add(p,arcname=str(p.relative_to(out)),recursive=False)
    print(mode,sha((out/'transfer.sha256').read_bytes()))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    build(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
