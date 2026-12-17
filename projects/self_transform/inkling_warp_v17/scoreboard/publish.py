"""Narrow allowlists for the new development materials. Never enumerate nearby files."""
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import re,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'runner')]
from prepare import read,save,unique,digest
from accept import make
from prepare import split


def manifest(p):
    result=unique([(k,h)for h,k in [line.split('  ')for line in p.read_text().splitlines()]])
    assert result and all(re.fullmatch('[0-9a-f]{64}',v) and re.fullmatch('[a-zA-Z0-9._/-]+',k) and
               not Path(k).is_absolute() and '..' not in k and k!='.' and str(Path(k))==k for k,v in result.items())
    return result


def check(base,pins):
    for name,sha in pins.items():assert digest((base/name).read_bytes())==sha,name


def public(name,data):
    assert not name.endswith(('.raw','.skill','.f32','.bin','.env'))
    assert name.endswith(('.json','.py','.md'))
    assert 0<len(data)<12*1024**2
    data.decode()
    # Only the allowlisted exercise material can be included.
    private=(b"/home/",b"/Users/",b"PRIVATE KEY",b"SECRET",b"API_KEY",b"http:",b"https:",b"@mac",b"password=",b"Bearer ")
    assert not any(t in data for t in private),name


def pack(base,pins,out):
    check(base,pins)
    assert not out.exists()
    with ZipFile(out,'x',compression=ZIP_DEFLATED)as z:
        for name in sorted(pins):
            v=(base/name).read_bytes()
            assert digest(v)==pins[name]
            public(name,v)
            info=ZipInfo(name,(2026,12,17,0,0,0))
            info.compress_type=ZIP_DEFLATED
            z.writestr(info,v)
    return digest(out.read_bytes())


def unpack(src,pins,where):
    where.mkdir(parents=True)
    with ZipFile(src)as z:
        assert sorted(z.namelist())==sorted(pins)
        assert sum(n.file_size for n in z.infolist())<44*1024**2
        for n in sorted(pins):
            p=where/n
            data=z.read(n)
            assert digest(data)==pins[n]
            public(n,data)
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as handle:handle.write(data)


def rebuild(src,where):
    original=where/'source'
    unpack(src,manifest(ROOT/'labels/inputs.sha256'),original)
    assert (original/'judge/score.py').read_bytes()==(ROOT/'labels/score.py').read_bytes()
    # The public task brief lives with the protocol. Only author and judge files are packaged.
    (original/'task').mkdir()
    with (original/'task/BRIEF.md').open('xb')as f:f.write((ROOT/'BRIEF.md').read_bytes())
    approved=original/'approved'
    make(original,approved)
    for name,h in manifest(ROOT/'labels/accepted.sha256').items():
        base=ROOT if name.startswith('runner/') else original
        assert digest((base/name).read_bytes())==h,name
    split(approved,approved/'decision.json',where/'stream')
    check(where,manifest(ROOT/'device/streams.sha256'))


def diagnostics():
    # Per-job packets, intermediate tensors, private ownership files and model rows are excluded.
    paths=['evidence/code/answers.json','evidence/code/execution.json']
    for i in [1,2,3,4,5]:
        parts=['divide/parity.json']
        if i!=2:parts+=['fit/lessons.json','after/advice.json','repeat/advice.json']
        paths.extend(f'train/r{i}/{n}'for n in parts)
    return paths


def publish(folder,where):
    assert not where.exists()
    where.mkdir()
    a=pack(folder,manifest(ROOT/'labels/inputs.sha256'),where/'decisions.zip')
    paths=diagnostics()
    pins={n:digest((folder/n).read_bytes())for n in paths}
    with (where/'readers.sha256').open('x') as f:
        for n in sorted(paths):f.write(pins[n]+'  '+n+'\n')
    b=pack(folder,pins,where/'readers.zip')
    q={}
    for m in ('alone','together','set','plain','retrieve'):
        q['evidence/main-inputs/'+m+'/inputs.json']=manifest(ROOT/'device'/(m+'.sha256'))['inputs.json']
    q['peer/inputs.json']=manifest(ROOT/'peer/transfer.sha256')['inputs.json']
    with (where/'inputs.sha256').open('x')as f:
        for n in sorted(q):f.write(q[n]+'  '+n+'\n')
    c=pack(folder,q,where/'inputs.zip')
    print(a,b,c)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    mode,src,dest=sys.argv[1:]
    assert mode in ['publish','rebuild']
    (publish if mode=='publish'else rebuild)(Path(src),Path(dest))
