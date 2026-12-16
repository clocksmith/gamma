"""Build only the experiment and guard in a new copy of the pinned GPU harness."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

root=Path(sys.argv[1]).resolve()
gpu=Path(__file__).resolve().parent
assert root.name=='doppler' and root.parent.name.startswith('warm') and not (root/'.git').exists()
for label in ('PAGED','CODE'):
    for h,name in map(str.split,(gpu/(label+'.sha256')).read_text().splitlines()):
        assert sha256((root/name).read_bytes()).hexdigest()==h,name


def output(name,value):
    file=root/name
    assert not file.is_symlink() and file.parent==root
    with file.open('x') as f:f.write(value)
    subprocess.run(['node','--check',file],check=True)
    print(sha256(file.read_bytes()).hexdigest(),name,sep='  ')


base=(root/'code.mjs').read_text()
prefix=base[:base.index('  try{\n    const ref=[];')].replace('st15_code','st15_warm').replace('study:"free"','study:"warm"')
include="""import {capture,historyDigest} from './warm-state.mjs';
import {resolvePrefillOptions} from './src/inference/pipelines/text/generator/session/generator-runtime.js';
"""
output('warm-state.mjs',(gpu/'warm-state.mjs').read_text())
output('warm.mjs',include+prefix+(gpu/'warm.js.in').read_text()+base[base.rindex("  await ready();log('complete'"):])
guard=(root/'code-guard.mjs').read_text()
output('warm-guard.mjs',guard.replace('^device','^warm').replace("'code.mjs'","'warm.mjs'"))
