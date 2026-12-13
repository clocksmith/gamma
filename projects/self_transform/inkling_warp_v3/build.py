from pathlib import Path
import hashlib
import json

v2=Path('../inkling_warp_v2')
s=(v2/'inverse.mjs').read_text()
assert hashlib.sha256(s.encode()).hexdigest()=='0628ae23ba7a65e5ee82f2f4f715337b552cab5666bd821607b9d525ed8ace5d'
s=s[:s.index("// No reads of edited weights")].replace("read('inverse.mjs')","read('qualify.mjs')")
s=s.replace("const {lattice,decode,change}=await import('./lattice.mjs');","""const {lattice}=await import('./lattice.mjs');
const {encode,decode,frobenius}=await import('./packet.mjs');
const op=await (await import('./shader.mjs')).kernel(dev);
async function init(buf) {
  const initial=new Uint16Array(await snapshot(buf));
  const {q,scale}=lattice(decodeFloat16Array(initial), W);
  const st={codes:op.storage(q),scales:op.storage(scale),view:buf};
  initial.fill(0);q.fill(0);scale.fill(0);
  return st;
}""")
s=s[:s.index('  const initial=new Uint16Array(await snapshot(w.buffer))')] + """  originalHash[l]=hash(new Uint8Array(await snapshot(w.buffer)));
  state[l]=await init(w.buffer);
""" + s[s.index('  conv[l] ='):]
s=s.replace('size: 512 * W * 4','size: 3 * W * 4')
s=s.replace('  const enc = rec ?', '  const enc = rec ?')
s=s.replace('  enc.copyBufferToBuffer(src, 0, keyBuffers[l], start * W * 4, n * W * 4);','''  for(const [i,at] of wanted.entries()){
    if(at>=start && at<start+n)enc.copyBufferToBuffer(src,(at-start)*W*4,keyBuffers[l],i*W*4,W*4);
  }''')
s=s.replace('let tap = false,','let wanted=[], tap = false,')
s=s[:s.index('globalThis.logitHook =')] + s[s.index('async function score('):]
s+=Path('qualify.inc.js').read_text()
s+="""}finally{await session?.close();await gpu.close()}
"""
Path('qualify.mjs').write_text(s)
tasks=['strict-range-string','tensor-byte-range']
choices=json.loads(Path('../inkling_warp_v1/fresh/choices.json').read_text())
src={}
for task in tasks:
    rows=Path('../inkling_warp_v1/first',task,'train.jsonl').read_text().splitlines()[:4]
    src[task]=[]
    for row,pos in zip(rows,choices[task]['positions']):
        m=json.loads(row)['messages']
        src[task].append(dict(messages=m[:2],target=m[2]['content'],mid=pos[1][0],
                             ids=[x[2] for x in pos],positions=pos))
Path('supports.json').write_text(json.dumps(src,indent=2)+'\n')
