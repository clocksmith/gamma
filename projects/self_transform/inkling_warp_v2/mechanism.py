"""Generate a standalone Doppler diagnostic from the verified inference path."""
from pathlib import Path
import hashlib

v1=Path('../inkling_warp_v1')
code=(v1/'confirm.mjs').read_bytes()
assert hashlib.sha256(code).hexdigest()=='3b0c53e14a2917b0959f5a3cf9b8741a706321187664fcbd1d7f15295f115b55'
s=code.decode()
def block(a,b):
    i=s.index(a)
    return s[i:s.index(b,i)]
r=block('import assert','async function lora')
r+=block('try{\n const access','const orig =')
r=r.replace("read('confirm.mjs')","read('inverse.mjs')")
r+="""const keyBuffers=[], conv=[], keys=[], state=[];
const {decodeFloat16Array}=await import('./node_modules/dopplerx/src/formats/float16.js');
const {lattice,decode,change}=await import('./lattice.mjs');
const originalHash=[];
"""
r+=block('const gamma =','  orig[l] =')
r+="""
  const initial=new Uint16Array(await snapshot(w.buffer));
  assert.equal(initial.length,W*H);
  originalHash[l]=stamp(initial);
  state[l]=lattice(decodeFloat16Array(initial), W);
  initial.fill(0);
"""
r+=block('  conv[l] =','function pack(')
r+=Path('inverse.inc.js').read_text()
r+=s[s.index('for(const l of layers)keyBuffers[l].destroy()'):]
assert 'orig[' not in r and 'choices.json' not in r and 'original(site(' not in r
Path('inverse.mjs').write_text(r)
