"""Rebuild one private worker from v16. Use only the queue and original study runtime."""
from pathlib import Path
import subprocess,sys,tarfile
from inputs import build
from prepare import canonical,digest

HERE=Path(__file__).resolve().parent
BASE='f966eb98357a0c1aac59be13580f07cd76030922c629f96912141565473d27fe'
GUARD='af245c1fbd050cf064ddff99be3b52310e490242970902cf65c3a2a25a9fd3b9'


def once(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)


def assemble(owner,book,tokenizer,mode,dest,queue):
    top=(owner/'transfer.sha256').read_bytes()
    assert digest(top)==BASE
    closure=owner/'worker/doppler/closure.sha256'
    assert digest(closure.read_bytes())+'  worker/doppler/closure.sha256' in top.decode().splitlines()
    guard=(book/'guard.mjs').read_bytes()
    assert digest(guard)==GUARD
    payload=canonical(build(owner/'inputs.json',tokenizer,mode,queue))
    dest.mkdir()
    folder=dest/'worker/doppler'
    folder.mkdir(parents=True)
    files={}
    for line in closure.read_text().splitlines():
        pin,path=line.split('  ')
        assert not Path(path).is_absolute() and '..' not in path and path not in files
        data=(closure.parent/path).read_bytes()
        assert digest(data)==pin
        if path=='review.mjs':data=(HERE/path).read_bytes()
        if path=='study.mjs':
            script=once(data.decode(),digest((owner/'inputs.json').read_bytes()),digest(payload))
            script=once(script,'run_name=owner_session','run_name=project_'+mode)
            script=once(script,'eval_dataset_paths=none','eval_dataset_paths=paired_jobs')
            script=once(script,'assert.equal(pack.mode,["smoke", "plain", "cache", "retrieve"][Number(sequence)]);',
                        "assert.equal(pack.mode,'"+mode+"');assert.equal(sequence,pack.toy?'0':'2');")
            data=script.encode()
        out=folder/path
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_bytes(data)
        files[path]=digest(data)
    for n in ('review.mjs','study.mjs'):
        subprocess.run(['node','--check',folder/n],check=True)
    manifest=''.join(f'{h}  {p}\n' for p,h in sorted(files.items())).encode()
    top={'inputs.json':payload,'guard.mjs':guard,'worker/doppler/closure.sha256':manifest}
    for f,data in top.items():(dest/f).write_bytes(data)
    packed=''.join(f'{digest(z)}  {f}\n' for f,z in top.items()).encode()
    (dest/'transfer.sha256').write_bytes(packed)
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():z.add(p,arcname=str(p.relative_to(dest)),recursive=False)
    print(dest.name,digest(packed))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    owner,book,tokenizer,mode,dest,*extra=sys.argv[1:]
    assert len(extra)<=1
    assemble(Path(owner),Path(book),Path(tokenizer),mode,Path(dest),Path(extra[0]) if extra else None)
