"""Test packaging with temporary, explicitly synthetic data only."""
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile
from publish import pack,unpack,digest,manifest,public
from cards import order,RAW,desc


def rejects(fn,*args):
    try:fn(*args)
    except (ValueError,AssertionError,UnicodeError,FileExistsError):
        return
    raise AssertionError('unexpected acceptance')


def test():
    methods=list(order())
    assert len(methods)==len(set(methods))==len(set(map(desc,methods)))==55
    assert methods[:5]==list(RAW) and methods[5]=='code'
    assert all('lora2' not in m or m=='alone-lora2' for m in methods)
    for name in ['teacher.bin','model.skill','activation.f32','row.raw','.env']:
        rejects(public,name,b'empty')
    for b in [b'',b'\xff',b'/home/guest',b'Bearer example']:
        rejects(public,'answers.json',b)
    with TemporaryDirectory() as d:
        base=Path(d)
        a=b'{"example":true}'
        p=base/'probe'
        key='case.json'
        for k in ['../case.json','/data/a.json','./case.json','q//r.json','a/./b','.', 'dir/']:
            p.write_text(digest(a)+'  '+k+'\n')
            rejects(manifest,p)
        p.write_text(2*(digest(a)+'  '+key+'\n'))
        rejects(manifest,p)
        p.write_text(digest(a)+'  '+key+'\n')
        pins=manifest(p)
        (base/key).write_bytes(a)
        z=base/'sample.zip'
        sha=pack(base,pins,z)
        assert pack(base,pins,base/'another.zip')==sha
        packed=base/'opened'
        unpack(z,pins,packed)
        assert (packed/key).read_bytes()==a
        rejects(unpack,z,pins,packed)
        rejects(unpack,z,{key:digest(b'changed')},base/'changed')
        with ZipFile(z,'a') as f:f.writestr('extra',b'no')
        rejects(unpack,z,pins,base/'extra')
    print('55 unique entries, repeat packing, malformed manifests and unapproved files checked.')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    test()
