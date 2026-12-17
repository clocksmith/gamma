"""Compact public record for a fully finished stream. Keep original states in the local replay pack."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import argparse
import re

from verify import verify
from score import read,score

METHODS=('teacher','lora4nearest','lora4fit','lora8nearest','lora8fit',
         'rev4nearest','rev4fit','rev8nearest','rev8fit')
EVENTS=('events.jsonl','monitor.jsonl','status','health','checks.sha256','predictions.json',
        'replication.json','report.json','metrics.json','grade.json')
FITTED=('ledger.json','files.sha256')
REPLAY=('grade.json','report.json','timing.jsonl','predictions.json','other-runtime.json')
BANS=(b'/home/',b'/Users/',b'API_KEY',b'SECRET',b'http:',b'https:')


def files():
    for tag,names in [('stream',EVENTS),('compiled',FITTED),('replay',REPLAY)]:
        for file in names:
            yield tag+'/'+file
    for job in range(1,21):
        for method in METHODS:
            yield f'compiled/j{job:02d}-{method}.bin'


def emit(folder,dst,mode):
    src={'stream':folder/'runs'/(mode+'.desk01'),'compiled':folder/'transfer'/(mode+'fit'),
         'replay':folder/'transfer'/(mode+'eval')}
    if not all(p.is_dir() for p in src.values()):raise ValueError('Incomplete')
    report,rows=verify(src['stream'],folder/mode/'inputs.json')
    assert report==read(src['stream']/'report.json') and report['mode']==mode
    assert read(src['stream']/'grade.json')==score(read(folder/'stream/truth.json'),read(src['stream']/'predictions.json'))
    assert read(src['replay']/'report.json')['ledger']==sha256((src['compiled']/'ledger.json').read_bytes()).hexdigest()
    for k in ('stream','compiled'):
        root=src[k]
        for line in (root/('checks.sha256' if k=='stream' else 'files.sha256')).read_text().splitlines():
            h,name=line.split('  ')
            assert re.fullmatch('[a-zA-Z0-9./_-]+',name) and not name.startswith('/') and '..' not in name
            assert h==sha256((root/name).read_bytes()).hexdigest()
    with ZipFile(dst,'x') as f:
        for name in files():
            key,base=name.split('/')
            raw=(src[key]/base).read_bytes()
            if not base.endswith('.bin'):
                assert all(s not in raw for s in BANS)
            info=ZipInfo(name)
            info.external_attr=0o100600<<16
            info.compress_type=ZIP_DEFLATED
            f.writestr(info,raw)
    print(mode,dst.stat().st_size,sha256(dst.read_bytes()).hexdigest())


def restore(filename,dest):
    dest.mkdir(exist_ok=False)
    with ZipFile(filename) as f:
        assert f.namelist()==list(files()) and sum(z.file_size for z in f.infolist())<12*2**20
        for name in files():
            target=dest/name
            target.parent.mkdir(exist_ok=True)
            with target.open('xb') as out:out.write(f.read(name))
    return dest


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertion checks')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['plain','cache','retrieve'])
    p.add_argument('folder',type=Path)
    p.add_argument('destination',type=Path)
    args=p.parse_args()
    emit(args.folder,args.destination,args.mode)
