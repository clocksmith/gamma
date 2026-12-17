"""Stable compact open receipts. The optional raw model observations stay local."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import re
import sys

FILES=('events.jsonl','monitor.jsonl','checks.sha256','status','health','audit.json')
SENSITIVE=(b'/home/',b'/Users/',b'PRIVATE KEY',b'SECRET',b'API_KEY',b'http:',b'https:')


def stamp(raw):
    return sha256(raw).hexdigest()


def check(run):
    lines=run.joinpath('checks.sha256').read_text().splitlines()
    names=set()
    for item in lines:
        match=re.fullmatch(r'([a-f0-9]{64})  ([a-zA-Z0-9.\-_/]+)',item)
        assert match and '..' not in item
        h,k=match.groups()
        assert not Path(k).is_absolute() and k not in names
        names.add(k)
        if k in FILES:
            assert stamp((run/k).read_bytes())==h
    assert {'events.jsonl','health','monitor.jsonl'}<=names
    assert run.joinpath('health').read_text().strip()=='ok' and run.joinpath('status').read_text().strip()=='0'


def archive(run,file):
    check(run)
    with ZipFile(file,'x') as z:
        for k in FILES:
            b=(run/k).read_bytes()
            assert len(b)<16*1024**2 and not any(x in b for x in SENSITIVE)
            info=ZipInfo(k,(1980,1,1,0,0,0))
            info.external_attr=0o100600<<16
            info.compress_type=ZIP_DEFLATED
            z.writestr(info,b)
    print(file.name,file.stat().st_size,stamp(file.read_bytes()))


def extract(file,run):
    run.mkdir(exist_ok=False)
    with ZipFile(file) as z:
        assert z.namelist()==list(FILES)
        assert sum(v.file_size for v in z.infolist())<22*1024**2
        for name in FILES:
            with (run/name).open('xb') as out:out.write(z.read(name))
    check(run)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    {'pack':archive,'open':extract}[sys.argv[1]](*map(Path,sys.argv[2:4]))
