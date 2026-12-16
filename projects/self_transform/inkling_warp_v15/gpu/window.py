"""Keep scheduled service windows out of new test units, without changing any trial."""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(sys.argv[1]).resolve()
if root.name != 'doppler' or (root / '.git').exists():
    raise ValueError('scratch Doppler required')
code = (root / 'scale.mjs').read_bytes()
if sha256(code).hexdigest() != 'bfb00a0503709a98520885bc1cf462a0cf2a8b91fb51c586a750f755346fd0f2':
    raise ValueError('original harness')
mark = """  async function serviceWindow(){
    const phase=Date.now()%900000;
    if(phase>=35000 && phase<865000)return;
    const ms=(935000-phase)%900000;
    guard();
    await new Promise(resolve=>setTimeout(resolve,ms));
    guard();
    log('window',{phase,ms});
  }
"""
src = code.decode()
for key, pad in [
    ("  async function trial(kind,pair,flip,arm){", mark),
    ("      for(const f of [i%2,1-i%2])await trial('noise',i,f,'null');", '      await serviceWindow();\n'),
    ("        const pair=2*i+(i+j)%2;", '        await serviceWindow();\n'),
]:
    if src.count(key) != 1:
        raise ValueError(key)
    src = src.replace(key, pad+key)
out = root / 'scale-window.mjs'
with out.open('x') as f:
    f.write(src)
print(sha256(out.read_bytes()).hexdigest(), out.name)
