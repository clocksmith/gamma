"""Specialize the pinned exact slot simulator and share it with the device study."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

here=Path(__file__).resolve().parent
out=Path(sys.argv[1]).resolve()
assert out.is_dir() and out.name.startswith('counts')


def code(name):
    ref={Path(f).name:h for h,f in map(str.split,(here.parent/'SLOTS.sha256').read_text().splitlines())}
    path=here/name
    assert ref[name]==sha256(path.read_bytes()).hexdigest()
    return path.read_text()


def add(name,s):
    dst=out/name
    with dst.open('x') as f:f.write(s)
    subprocess.run(['node','--check',dst],check=True)
    print(sha256(dst.read_bytes()).hexdigest(),name,sep='  ')


s=code('slots.mjs')
for a,b in [('slots(layout,policy)','slots(layout,policy,prior=null)'),
            ('choices && names.includes(policy)','choices && (names.includes(policy) || policy==="prior")'),
            ("if(policy==='clock')","if(policy==='prior')return prior[who];\n    if(policy==='clock')")]:
    assert s.count(a)==1
    s=s.replace(a,b)
add('profile-slots.mjs',s)
s=code('slots_screen.mjs').split('\nlayoutTest();')[0]
for a,b in [("'./slots.mjs'","'./profile-slots.mjs'"),
            ("trial(calls,layout,policy)","trial(calls,layout,policy,prior=null)"),
            ("binder=slots(layout,policy)","binder=slots(layout,policy,prior)")]:
    assert s.count(a)==1
    s=s.replace(a,b)
add('profile-screen.mjs',s+(here/'profile.js.in').read_text())
