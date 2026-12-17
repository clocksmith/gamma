"""Build the larger-model worker in a new directory. No model, secret or answer key in transit."""
import sys
from pathlib import Path
import tarfile
from prompts import stamp

HERE=Path(__file__).resolve().parent
PAYLOAD='96a086c947b0eb70334701e30502798855c8af94a4b74e89cd13d15ca2703e15'
GUARD='af245c1fbd050cf064ddff99be3b52310e490242970902cf65c3a2a25a9fd3b9'


def make(pack,guard,dest):
    assert stamp(pack.read_bytes())==PAYLOAD and stamp(guard.read_bytes())==GUARD
    assert not dest.exists() and not dest.with_suffix('.tgz').exists()
    root=dest/'worker/doppler'
    root.mkdir(parents=True,mode=0o700)
    extra=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    original=guard.read_text()
    s=original.replace("['18']","['30']").replace("...node,'study.mjs'", "'/usr/bin/python3','-B','study.py'")
    s=s.replace('20 local jobs, isolated feedback, ','Larger local control, isolated, ')
    assert s.count("['30']")==1 and s.count("'-B','study.py'")==1
    (dest/'guard.mjs').write_text(s)
    (dest/'inputs.json').write_bytes(pack.read_bytes())
    manifest=[]
    for name in ('study.py','prompts.py'):
        data=(HERE/name).read_bytes()
        compile(data,name,'exec')
        (root/name).write_bytes(data)
        manifest.append(stamp(data)+'  '+name+'\n')
    (root/'closure.sha256').write_text(''.join(manifest))
    (dest/'transfer.sha256').write_text(''.join(stamp((dest/name).read_bytes())+'  '+name+'\n' for name in extra))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz') as tar:
        for path in sorted(dest.rglob('*')):
            if path.is_file():tar.add(path,arcname=str(path.relative_to(dest)),recursive=False)
    print((dest/'transfer.sha256').read_text(),end='')


if __name__=='__main__':
    if not __debug__: raise SystemExit('Enable assertions')
    make(*map(Path,sys.argv[1:]))
