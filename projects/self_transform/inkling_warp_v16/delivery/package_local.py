"""Export or reopen just the data for one approved peer. Retain private observations locally."""
from io import BytesIO
from zipfile import ZIP_STORED,ZipFile,ZipInfo
from pathlib import Path
import hashlib
import json
import argparse

def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(root,files):
    # Use a locally pinned input. Do not trust authorization data from an imported file.
    plan=json.loads((root/'inputs.json').read_bytes())
    assert set(files)=={j+'.skill' for j in plan['approval']}
    for j,stamp in plan['approval'].items():
        b=files[j+'.skill']
        assert 0<len(b)<=40000 and len(b)==stamp['bytes'] and digest(b)==stamp['digest']
    assert 0<sum(map(len,files.values()))<=400000


def create(root):
    shelf=root/'worker/doppler/skills'
    files={x.name:x.read_bytes() for x in shelf.iterdir() if x.is_file()}
    verify(root,files)
    b=BytesIO()
    with ZipFile(b,'w') as z:
        for k,v in sorted(files.items()):
            info=ZipInfo(k,(1980,1,1,0,0,0))
            info.external_attr=0o100600<<16
            z.writestr(info,v)
    return b.getvalue()


def open_package(root,b):
    assert len(b)<=404000
    with ZipFile(BytesIO(b)) as z:
        info=z.infolist()
        assert len(info)==len(set(z.namelist()))<=20
        assert all(f.compress_type==ZIP_STORED and f.file_size==f.compress_size<=40000 for f in info)
        assert sum(f.file_size for f in info)<=400000
        files={f.filename:z.read(f) for f in info}
        verify(root,files)
        return files


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('worker',type=Path)
    p.add_argument('target',type=Path)
    args=p.parse_args()
    raw=create(args.worker)
    files=open_package(args.worker,raw)
    assert all((args.worker/'worker/doppler/skills'/k).read_bytes()==v for k,v in files.items())
    with args.target.open('xb') as f:
        args.target.chmod(0o600)
        f.write(raw)
    assert args.target.read_bytes()==raw
    print(len(files),'files',sum(map(len,files.values())),'unpacked',len(raw),'packed',digest(raw))
