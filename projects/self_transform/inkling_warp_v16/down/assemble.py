"""Add read-only activation capture to the original, pinned WebGPU worker."""
from pathlib import Path
import sys
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from verify import FILES, MODES, CLOSURE
from chronology import digest
from branch.package import GUARD,replace

ENGINE='src/inference/pipelines/text/execution/schedule-executor.js'
MOE='src/gpu/kernels/inkling-ops.js'


def extend(name,b):
    if name=='review.mjs':
        return (HERE/'forks.mjs').read_bytes()
    if name=='states.mjs':
        return (HERE/'states.mjs').read_bytes()
    if name not in {ENGINE,MOE,'study.mjs','partition.mjs'}:
        return b
    s=b.decode()
    if name=='study.mjs':
        s=s.replace('92c70debf9a1d85cd22f02afcc4eeae34f5dfe967c08e39e7ad99e2fbf43c2d4',FILES[0])
        assert s.count(FILES[0])==1
        s=replace(s,'run_name=job_stream','run_name=expert_projection')
        s=replace(s,'capture:deviceReader.capture,','''capture:deviceReader.capture,
    gates:(rec,n,w)=>deviceReader.gates(rec,position,n,w),
    experts:(rec,n,b,g)=>deviceReader.experts(rec,position,n,b,g),''')
    if name==ENGINE:
        s=replace(s,'cut.mark(recorder,0,startPos,numTokens);','''cut.mark(recorder,0,startPos,numTokens);
    cut.capture(recorder,0,hiddenBuffer,startPos,numTokens,hiddenSize);''')
    if name==MOE:
        s=replace(s,'    const packed=[moeWeights.gateUpProj,moeWeights.downProj];','''    if(layer===23)study.gates(recorder,numTokens,weightsBuf);
    const packed=[moeWeights.gateUpProj,moeWeights.downProj];''')
    if name=='partition.mjs':
        s=replace(s,'async (fields,indices,count)=>{','async (fields,indices,count,group)=>{')
        s=replace(s,'      await swiglu(count);','''      await swiglu(count);
      if(i===23){
        assert(group&&group.length===count&&!restricted);
        globalThis.study.experts(rec,n,a,group);
      }''')
        s=replace(s,'run(isCold?bank.stage:gpu,bank.indices,k);','run(isCold?bank.stage:gpu,bank.indices,k,g.ids);')
    return s.encode()


def build(base,mode,dest):
    assert mode in ('smoke','plain','cache')
    origin=base/'worker/doppler'
    content=(origin/'closure.sha256').read_bytes()
    payload=(base/'inputs.json').read_bytes()
    guard=(base/'guard.mjs').read_bytes()
    baseline="ae83e745f0a4cf5d46d7a6e60f34ddcb84760d7a912bc4a61ceb27998fe39fd2" if mode=="smoke" else CLOSURE
    assert digest(content)==baseline and digest(payload)==FILES[MODES.index(mode)] and digest(guard)==GUARD
    dest.mkdir(exist_ok=False,parents=True)
    d=dest/'worker/doppler'
    index={}
    changed=[]
    for line in content.decode().splitlines():
        h,name=line.split('  ')
        assert '..' not in Path(name).parts and not Path(name).is_absolute() and name not in index
        b=(origin/name).read_bytes()
        assert digest(b)==h
        value=extend(name,b)
        p=d/name
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_bytes(value)
        index[name]=digest(value)
        if value!=b:
            changed.append(name)
            subprocess.run(['node','--check',p],check=True)
    assert set(changed)=={'review.mjs','study.mjs','states.mjs','partition.mjs',ENGINE,MOE}
    tag=''.join(f'{h}  {k}\n' for k,h in sorted(index.items())).encode()
    (d/'closure.sha256').write_bytes(tag)
    (dest/'guard.mjs').write_bytes(guard)
    (dest/'inputs.json').write_bytes(payload)
    entries=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    (dest/'transfer.sha256').write_text(''.join(f'{digest((dest/k).read_bytes())}  {k}\n' for k in entries))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as bundle:
        for path in sorted(dest.rglob('*')):
            if path.is_file():bundle.add(path,arcname=str(path.relative_to(dest)),recursive=False)
    print(mode,len(index),digest(tag),digest(payload))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    build(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))
