"""Save the ongoing route hash and first-result hash without consuming either."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

root=Path(sys.argv[1]).resolve()
gpu=Path(__file__).resolve().parent
assert root.name=='doppler' and root.parent.name.startswith('warm') and not (root/'.git').exists()
for manifest in ('CODE','WARM','WARM-WINDOW'):
    for h,name in map(str.split,(gpu/(manifest+'.sha256')).read_text().splitlines()):
        assert sha256((root/name).read_bytes()).hexdigest()==h,name


def change(text,a,b):
    assert text.count(a)==1,a
    return text.replace(a,b)


pages=change((root/'code-pages.mjs').read_text(),"orders:trace.digest('hex')","orders:trace.copy().digest('hex')")
run=change((root/'warm-window.mjs').read_text(),"'./code-pages.mjs'","'./warm-fix-pages.mjs'")
run=change(run,"const head=first;","const head=first,entry=hashes[0];")
run=change(run,"entry:hashes[0],count:","entry,count:")
guard=change((root/'warm-window-guard.mjs').read_text(),"'warm-window.mjs'","'warm-fix.mjs'")
for name,value in (('warm-fix-pages.mjs',pages),('warm-fix.mjs',run),('warm-fix-guard.mjs',guard)):
    file=root/name
    with file.open('x') as f:f.write(value)
    subprocess.run(['node','--check',file],check=True)
    print(sha256(file.read_bytes()).hexdigest(),name,sep='  ')
