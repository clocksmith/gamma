"""Turn the pinned revision runner into a local text client. Do not include the study queue."""
from pathlib import Path
import json
import subprocess
import sys
import tarfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'branch'))
from package import GUARD,INPUT,sha,replace

BASE='15a0917d4f6924c8208179b3c670baedf68c955b0a1321afecf37c417ec8063a'
TOKENIZER='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'


def rewrite(source,data):
    line,=[x for x in source.splitlines()if x.startswith("assert.equal(sha(input),")]
    code=replace(source,line,"assert.equal(sha(input),'"+sha(data)+"');")
    code=replace(code,'run_name=revision_book','run_name=owner_session')
    code=replace(code,'eval_dataset_paths=job_stream','eval_dataset_paths=none')
    code=replace(code,'  let shelf;',"""  const books={};
  const shelf=()=>Object.fromEntries(Object.entries(books).map(([k,v])=>[k,v.stats()]));""")
    code=replace(code,'    shelf??=branches(device,state,layout);',"""    const which=name[0]==='job'?'lessons':name[0];
    const branch=books[which]??=branches(device,state,layout);""")
    code=replace(code,"shelf.capture(ids,ticket,name[1]==='chat')","branch.capture(ids,ticket,name[1]==='start')")
    code=replace(code,"await run({shelf:()=>shelf.stats(),","""await run({shelf,encode:t=>state.tokenizer.encode(t),
               signature:()=>historyDigest(device,state,position),""")
    return code.encode()


# The owner session receives live text. Preserve the original study, including its pinned tokenizer.
SOURCE_FIX={
    'src/inference/tokenizers/bundled.js':(
        'bb5ddaa613f122afb36d24a402585269108a89d8a7acd723fc0aebf20d412a10',
        '461b28c10be00e112769d46d3270a0f1b155823f891402f0053f3e55554b507e'),
    'src/inference/tokenizers/types.d.ts':(
        '8d5f740b33f4a2a455d4bece3afce071c0eecc2843494549e922dbd519204872',
        'bf4e78d91375ebb6c4b515bf7777cf5c4d78784c88fabe6ccd0eaf757b042bfd')}


def build(src,dest,doppler):
    tree=src/'worker/doppler'
    original=(tree/'closure.sha256').read_bytes()
    data=(src/'inputs.json').read_bytes()
    guard=(src/'guard.mjs').read_bytes()
    assert sha(original)==BASE and sha(data)==INPUT and sha(guard)==GUARD
    packet=json.loads(data)
    fixed={k:packet[k]for k in ['chat','role','grammar','recall']}
    fixed.update(mode='smoke',tokenizer=TOKENIZER)
    assert len(fixed['chat'])==3000 and len(fixed['role'])==62 and len(fixed['recall'])==2
    new=(json.dumps(fixed,separators=(',',':'),sort_keys=True)+'\n').encode()
    folder=dest/'worker/doppler'
    dest.mkdir(parents=True,exist_ok=False)
    folder.mkdir(parents=True)
    # Dedicated command and response descriptors, separate from the worker and guard logs.
    (dest/'guard.mjs').write_text(replace(guard.decode(),"stdio:['ignore',log,log]","stdio:[0,log,log,3]"))
    (dest/'inputs.json').write_bytes(new)
    names={}
    for line in original.decode().splitlines():
        h,n=line.split('  ')
        assert n not in names and not n.startswith('/') and '..' not in Path(n).parts
        b=(tree/n).read_bytes()
        assert sha(b)==h
        if n in SOURCE_FIX:
            assert h==SOURCE_FIX[n][0]
            b=(doppler/n).read_bytes()
            assert sha(b)==SOURCE_FIX[n][1]
        if n=='review.mjs':b=(HERE/'port.mjs').read_bytes()
        if n=='study.mjs':b=rewrite(b.decode(),new)
        f=folder/n
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(b)
        names[n]=sha(b)
    assert set(SOURCE_FIX)<=names.keys()
    for p in [HERE/'spec.mjs',HERE/'controller.mjs',HERE.parent/'delivery/skill.mjs']:
        assert p.name not in names
        blob=p.read_bytes()
        (folder/p.name).write_bytes(blob)
        names[p.name]=sha(blob)
    seq=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    cli=['client.mjs','trial.mjs','terminal.mjs']
    for n in cli:(dest/n).write_bytes((HERE/n).read_bytes())
    for f in [folder/n for n in ('review.mjs','study.mjs','controller.mjs','spec.mjs','skill.mjs')]+[dest/n for n in cli+['guard.mjs']]:
        subprocess.run(['node','--check',str(f)],check=True)
    manifest=''.join(f'{h}  {n}\n'for n,h in sorted(names.items())).encode()
    (folder/'closure.sha256').write_bytes(manifest)
    (dest/'transfer.sha256').write_text(''.join(f'{sha((dest/n).read_bytes())}  {n}\n'for n in seq+cli))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as z:
        for f in sorted(dest.rglob('*')):
            if f.is_file():z.add(f,arcname=str(f.relative_to(dest)),recursive=False)
    print(dest.name,len(names),sha(manifest))


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    build(*map(Path,sys.argv[1:]))
