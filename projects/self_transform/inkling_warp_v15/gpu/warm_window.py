"""Use the existing idle-window rule before each measured request."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

root=Path(sys.argv[1]).resolve()
gpu=Path(__file__).resolve().parent
assert root.name=='doppler' and root.parent.name.startswith('warm') and not (root/'.git').exists()
for h,name in map(str.split,(gpu/'WARM.sha256').read_text().splitlines()):
    assert sha256((root/name).read_bytes()).hexdigest()==h,name
window=(gpu/'window.py').read_text()
mark=window.split('mark = """')[1].split('"""')[0]
assert mark.startswith('  async function serviceWindow(){') and 'phase>=35000 && phase<865000' in mark
orig=(root/'warm.mjs').read_text()
line='  async function request(arm,index,round,order){'
assert orig.count(line)==1
shifted=orig.replace(line,mark+line+'\n    await serviceWindow();')
guard=(root/'warm-guard.mjs').read_text().replace("'warm.mjs'","'warm-window.mjs'")
for name,value in (('warm-window.mjs',shifted),('warm-window-guard.mjs',guard)):
    file=root/name
    with file.open('x') as f:f.write(value)
    subprocess.run(['node','--check',file],check=True)
    print(sha256(file.read_bytes()).hexdigest(),name,sep='  ')
