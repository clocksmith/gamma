"""Record which Doppler capability check returned false. Keep the check intact."""
import hashlib
from pathlib import Path
p=Path('node_modules/dopplerx/src/inference/pipelines/text/generator/session/sequence-state.js')
assert hashlib.sha256(p.read_bytes()).hexdigest()=='ad96dabf2bb41f1c4adeaab46b21340bf1bcd9c1a41bfb2507fa8c29957c3517'
s=p.read_text()
a=s.index('export function supportsGenerationContext(state) {')
b=s.index('\n}',a)
lines=s[a:b].splitlines()
for i,line in enumerate(lines):
    if 'return false;' in line:
        lines[i]=line.replace('return false;',"{ globalThis.noContext={line:"+str(s[:a].count('\n')+i+1)+",layout:state.kvCache?.layout, class:state.kvCache?.constructor?.name}; return false; }")
p.write_text(s[:a]+'\n'.join(lines)+s[b:])
print(hashlib.sha256(p.read_bytes()).hexdigest(),str(p))
