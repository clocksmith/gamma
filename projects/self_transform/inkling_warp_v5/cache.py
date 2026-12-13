"""In an isolated copy only, park the shared demonstration prefix instead of the query."""
import hashlib
from pathlib import Path
p=Path('node_modules/dopplerx/src/inference/pipelines/text/generator/session/sequence-state.js')
assert hashlib.sha256(p.read_bytes()).hexdigest()=='a7d08f91e361d1e3d6ca34f4fc0cf927e80d5de8a09131bd9936be08c9492c1a'
s=p.read_text()
pos=s.index('  return end;',s.index('export function generationContextCheckpointLength'))
p.write_text(s[:pos]+'''  const ids = globalThis.fixedDemoPrefix;
  if (ids) {
    if (ids.length > end || !ids.every((x,i)=>x===inputIds[i])) throw Error('Mismatched demonstration prefix');
    return ids.length;
  }
'''+s[pos:])
