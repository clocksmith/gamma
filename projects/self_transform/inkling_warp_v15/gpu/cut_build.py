"""Bind an inactive-by-default hook in a disposable, already checked DEVICE tree."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
gpu = Path(__file__).resolve().parent
hook = 'src/inference/pipelines/text/loop/loop-transaction.js'
assert root.name=='doppler' and root.parent.name.startswith('splice') and not (root/'.git').exists()
assert not (root/'cut-test.mjs').exists()
for label in ('PAGED','CODE'):
    for h,name in map(str.split,(gpu/(label+'.sha256')).read_text().splitlines()):
        assert sha256((root/name).read_bytes()).hexdigest()==h,name
original = (root/hook).read_bytes()
assert sha256(original).hexdigest()=='fcdf863543195e74f39796f5587be15d891bd461c53e86ca5e838546933b3e50'
assert sha256((root/'src/gpu/kernels/inkling_conv_history_update.wgsl').read_bytes()).hexdigest()==\
       '059919ccca8077c41e2dab7c245e73c49025b2685435249ffd324cb39f64f62b'


def write(name,source):
    path = root/name
    assert name==hook or not path.exists()
    assert root in path.resolve().parents and not path.is_symlink()
    with path.open('w' if name==hook else 'x') as f:
        f.write(source)
    subprocess.run(['node','--check',path],check=True)
    print(sha256(path.read_bytes()).hexdigest(),name,sep='  ')


key = '    const result = await action(scopedOpts);'
assert original.decode().count(key)==1 and (root/hook).stat().st_nlink==1
write(hook,original.decode().replace(key,key+'\n    await globalThis.study?.shorten?.(state,journal,shadow);'))
base=(root/'code.mjs').read_text()
pre=base[:base.index('  let tokens,hashes,first;')].replace('st15_code','st15_cut').replace('study:"free"','study:"cut"')
include="""import {cut} from './cut.mjs';
import {resolvePrefillOptions} from './src/inference/pipelines/text/generator/session/generator-runtime.js';
"""
write('cut.mjs',(gpu/'cut.mjs').read_text())
write('cut-test.mjs',include+pre+(gpu/'cut.js.in').read_text()+base[base.rindex("  await ready();log('complete'"):])
guard=(root/'code-guard.mjs').read_text()
guard=guard.replace('^device','^splice').replace("minutes:99","minutes:25").replace("Math.floor(5400-","Math.floor(900-")
write('cut-guard.mjs',guard.replace("'code.mjs'","'cut-test.mjs'"))
