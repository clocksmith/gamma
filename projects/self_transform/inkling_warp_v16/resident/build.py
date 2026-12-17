"""Move the staged half onto the same GPU, retaining the shared-history experiment."""
from pathlib import Path
import subprocess
import sys
import tarfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'branch'))
from package import GUARD,INPUT,sha,short,replace

OLD='861296d40ffa8db999b8d53c01211cffc5ca0bc6d15a145fb80cdaa836c443ba'


def shader(s):
    # The ordinary router returns logical expert IDs in token / top-k order.
    s=replace(s,'let route = descriptor >> 16u;', 'let route = item;')
    s=replace(s,'let destination = select(item, route, u.input_per_route != 0u);',
                'let destination = item;')
    return replace(s,'let expert_idx = (descriptor >> 8u) & 255u;', 'let expert_idx = descriptor;')


def study(s):
    s=replace(s,"  setDeviceMemoryBudget(device,13*gib);",
              "  assert(!jet);\n  const limit=13*gib+7835222016;\n  setDeviceMemoryBudget(device,limit);")
    s=replace(s,"m.peakBytes<=13*gib","m.peakBytes<=limit")
    s=replace(s,"streamed:jet,...mem()","streamed:jet,maxBinding:device.limits.maxStorageBufferBindingSize,limit,...mem()")
    s=replace(s,"await gen._commitPrefillHiddenChunk(h);await ready();",
              "await gen._commitPrefillHiddenChunk(h);await ready();await pages.flush();")
    s=replace(s,"    assert(row.length>200010);","    await pages.flush();assert(row.length>200010);")
    s=replace(s,"    const s=pages.stats();",
              "    const s=pages.stats();assert.equal(s.resident,s.totalRoutes);assert.equal(s.upload,0);")
    return replace(s,'run_name=share_history','run_name=local_experts')


def modify(name,data):
    if name=='study.mjs':return study(data.decode()).encode()
    if name in ('part-mxfp8.wgsl','part-nvfp4.wgsl'):return shader(data.decode()).encode()
    if name=='divide.mjs':return (HERE/'bank.mjs').read_bytes()
    if name=='partition.mjs':return (HERE/'routes.mjs').read_bytes()
    return data


def assemble(base,dest,mode):
    if not __debug__:raise RuntimeError('enable assertions')
    assert mode in ['smoke','cache']
    src=base/'worker/doppler'
    full=(base/'inputs.json').read_bytes()
    guard=(base/'guard.mjs').read_bytes()
    claim=(src/'closure.sha256').read_bytes()
    assert sha(full)==INPUT and sha(guard)==GUARD and sha(claim)==OLD
    dest.mkdir(exist_ok=False,parents=True)
    target=dest/'worker/doppler'
    dest.joinpath('inputs.json').write_bytes(short(full) if mode=='smoke' else full)
    dest.joinpath('guard.mjs').write_bytes(guard)
    names={}
    for line in claim.decode().splitlines():
        digest,name=line.split('  ')
        assert name not in names and '..' not in Path(name).parts and not Path(name).is_absolute()
        original=(src/name).read_bytes()
        assert sha(original)==digest
        b=modify(name,original)
        f=target/name
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(b)
        names[name]=sha(b)
    for name in ['study.mjs','divide.mjs','partition.mjs']:
        subprocess.run(['node','--check',target/name],check=True)
    closure=''.join(f'{d}  {k}\n' for k,d in sorted(names.items())).encode()
    target.joinpath('closure.sha256').write_bytes(closure)
    seq=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    dest.joinpath('transfer.sha256').write_text(''.join(f'{sha((dest/k).read_bytes())}  {k}\n' for k in seq))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as out:
        for x in sorted(dest.rglob('*')):
            if x.is_file():out.add(x,arcname=str(x.relative_to(dest)),recursive=False)
    print(mode,len(names),sha(closure),sha((dest/'inputs.json').read_bytes()))


if __name__=='__main__':
    assemble(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
