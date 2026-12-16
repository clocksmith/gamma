"""Compose the experiment with the exact slot allocation and profile source."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

out=Path(sys.argv[1]).resolve()
gpu=Path(__file__).resolve().parent
assert out.name.startswith('counts') and out.is_dir()
for line in (gpu/'PROFILE.sha256').read_text().splitlines():
    h,name=line.split()
    assert sha256((out/name).read_bytes()).hexdigest()==h
s=(out/'profile-screen.mjs').read_text()
assert s.count('const output=[];')==1
s=s.split('const output=[];')[0]
dest=out/'allowance-screen.mjs'
with dest.open('x') as f:f.write(s+(gpu/'allowance.js.in').read_text())
subprocess.run(['node','--check',dest],check=True)
print(sha256(dest.read_bytes()).hexdigest(),dest.name,sep='  ')
