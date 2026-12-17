"""Pin the scheduler and model sources, role files and the two conversation tapes."""
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from prepare import HERE, packet, digest, packed
from branch.package import replace, GUARD

SOURCE='f490ae16ee70e59c9ec84ad3ca51e4b094cbf372b054960b729bc658e1e00339'


def study(s,h):
    old=next(v for v in s.splitlines() if v.startswith('assert.equal(sha(input),'))
    s=replace(s,old,'assert.equal(sha(input),'+json.dumps(h)+'[Number(sequence)]);')
    s=replace(s,'run_name=local_experts','run_name=visible_turns')
    s=replace(s,"import {layout,historyDigest}","import {layout,historyDigest,archive}")
    s=replace(s,'  async function restore(item,check=false){',"""  const freeze=async(ids,name)=>{
    assert.equal(position,ids.length);
    const ticket=key([name,sha(input),sha(raw),bankID,key(ids)]);
    return {ticket,ids,snap:await archive(device,state,ids,ticket)};
  };
  async function restore(item,check=false){""")
    return replace(s,'await run({shelf:',"""await run({archive:freeze,signature:()=>historyDigest(device,state,position),
               shelf:""")


def build(src,tokenizer,trial,full):
    root=src/'worker/doppler'
    original=(root/'closure.sha256').read_bytes()
    guard=(src/'guard.mjs').read_bytes()
    assert digest(original)==SOURCE and digest(guard)==GUARD
    raw=(src/'inputs.json').read_bytes()
    tapes=[packet(raw,tokenizer,test) for test in [True,False]]
    inputs=[packed(p) for p,_ in tapes]
    pins=[digest(p) for p in inputs]
    for (p,files),content,out in zip(tapes,inputs,[trial,full],strict=True):
        out.mkdir(exist_ok=False,parents=True)
        (out/'inputs.json').write_bytes(content)
        (out/'guard.mjs').write_bytes(guard)
        dest=out/'worker/doppler'
        table={}
        def save(k,data):
            assert k not in table and not Path(k).is_absolute() and '..' not in Path(k).parts
            target=dest/k
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
            table[k]=digest(data)
        for line in original.decode().splitlines():
            h,n=line.split('  ')
            b=(root/n).read_bytes()
            assert digest(b)==h
            if n=='study.mjs':b=study(b.decode(),pins).encode()
            if n=='review.mjs':b=(HERE/'turns.mjs').read_bytes()
            save(n,b)
        save('jobs.mjs',(HERE/'jobs.mjs').read_bytes())
        for j,f in files.items():save('skills/'+j+'.local',f)
        for f in ['jobs.mjs','study.mjs','review.mjs']:
            subprocess.run(['node','--check',dest/f],check=True)
        claim=''.join(f'{h}  {n}\n' for n,h in sorted(table.items())).encode()
        (dest/'closure.sha256').write_bytes(claim)
        order=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
        (out/'transfer.sha256').write_text(''.join(f'{digest((out/s).read_bytes())}  {s}\n' for s in order))
        with tarfile.open(out.with_suffix('.tgz'),'x:gz',compresslevel=2) as bundle:
            for k in sorted(out.rglob('*')):
                if k.is_file():bundle.add(k,arcname=str(k.relative_to(out)),recursive=False)
        print(out.name,len(table),digest(claim),digest(content),len(p['turns']),sum(map(len,files.values())))


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    build(*map(Path,sys.argv[1:]))
