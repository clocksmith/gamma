"""Build a local replay kit from open observations and reproduce the numerical reader."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import json
import sys

from show import show
from report import ROOT


def pack(work, dest):
    dest.mkdir(exist_ok=False)
    show(work,dest/'draft.html')
    include = {name:ROOT/name for name in (
        'EVIDENCE.sha256','FREEZE.sha256','KIT.md','CONTRACT.md','PLAN.md',
        'examples.json','requests.json','judge.json','author.json','adjudicate.py',
        'checker.py','controls.mjs','retrieve.mjs','states.mjs','check.mjs','readout.mjs')}
    for h,name in (s.split() for s in (ROOT/'EVIDENCE.sha256').read_text().splitlines()):
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        assert sha256((ROOT/name).read_bytes()).hexdigest()==h
        include[name]=ROOT/name
    for h,name in (s.split() for s in (ROOT/'FREEZE.sha256').read_text().splitlines()):
        if not name.startswith('../'):
            assert sha256((ROOT/name).read_bytes()).hexdigest()==h
            include[name]=ROOT/name
    include['draft.html']=dest/'draft.html'
    include['receipts/files/features.f32']=work/'files/features.f32'
    for phase in ('support','preview'):
        include['receipts/'+phase+'/samples.f32']=work/phase/'samples.f32'
    raw={k:src.read_bytes() for k,src in sorted(include.items())}
    raw['KIT.sha256']=''.join(f'{sha256(b).hexdigest()}  {k}\n' for k,b in raw.items()).encode()
    with ZipFile(dest/'draft-checks.zip','x') as archive:
        for name,content in raw.items():
            archive.writestr(ZipInfo(name),content,compress_type=ZIP_DEFLATED,compresslevel=6)
    for item in sorted(dest.iterdir()):
        print(item.name,item.stat().st_size,sha256(item.read_bytes()).hexdigest())


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable verification')
    pack(*map(Path,sys.argv[1:]))
