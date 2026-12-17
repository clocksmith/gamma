"""Ensure the receipt checker rejects corrupt decisions, program data and chronological inputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZIP_DEFLATED
from check_stream import BASE,audit
import json


def altered(original,dest,key,mutate):
    with ZipFile(original) as src,ZipFile(dest,'x',compression=ZIP_DEFLATED) as out:
        assert key in src.namelist()
        for name in src.namelist():
            raw=src.read(name)
            if name==key:
                changed=mutate(raw)
                assert raw!=changed
                raw=changed
            out.writestr(name,raw)


def wrong_reply(b):
    r=json.loads(b)
    k=next(iter(r['rev4fit']))
    r['rev4fit'][k]='11' if r['rev4fit'][k]!='11' else '10'
    return json.dumps(r).encode()


def main():
    data=BASE/'receipts/queues'
    archive,queue=data/'plain.zip',data/'plain.json'
    for key,f in [('compiled/j01-rev4fit.bin',lambda x:x[:-1]+bytes([x[-1]^1])),
                  ('replay/predictions.json',wrong_reply),
                  ('stream/events.jsonl',lambda b:b.replace(b'"i":0,',b'"i":1,',1))]:
        with TemporaryDirectory() as path:
            dest=Path(path)/archive.name
            altered(archive,dest,key,f)
            try:
                audit(dest,queue,Path(path)/'unpacked')
            except AssertionError:
                print('Rejected',key)
            else:
                raise AssertionError(key)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    main()
