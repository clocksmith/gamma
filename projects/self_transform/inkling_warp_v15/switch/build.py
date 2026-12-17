"""Derive an isolated Reploid scheduler worker from the full-expert Step 1 source."""
from pathlib import Path
import subprocess
import sys
from pack import build, HERE
sys.path.insert(1,str(HERE.parent/'language'))
from assemble import change, files, scheduler, pin, digest

INPUT='07816b1d0fbaa45b8f0f6edb7c50ecd05e1a37e0de641359cb01ac1fceb6af8b'

RANK="""
  // The last returned token is unconsumed, as in the original generation loop.
  const rank=async(ids,options)=>{
    assert(ids.length>0 && position+ids.length<=8192);
    const row=await gen._prefillInputIdsToLogits(ids,{...opts});
    await ready();
    assert(row.length>200010);
    let id=0;
    for(let j=0;j<row.length;j++){
      assert(Number.isFinite(row[j]));
      if(row[j]>row[id])id=j;
    }
    if(options)id=options.reduce((x,y)=>row[y]>row[x]?y:x);
    return {id,hash:sha(Buffer.from(row.buffer,row.byteOffset,row.byteLength))};
  };
  try{
    const digest=n=>historyDigest(device,state,n);
    await play({identity:'sha256:'+sha(raw),pack,log,board,reset,restore,cache,probe,
                push,rank,stats,mem,digest,activity});
"""


def worker(root,repo):
    assert not (root/'.git').exists() and root.name=='doppler'
    names=files(root)+scheduler(root,repo)
    names.extend(k+'.bin' for k in build(root))
    names.append('registry.json')
    for src in (HERE/'bind.mjs',HERE/'run.mjs',HERE/'../language/session.mjs',HERE/'../gpu/rank1.wgsl'):
        with (root/src.name).open('xb') as handle:handle.write(src.read_bytes())
        names.append(src.name)
    s=(root/'study.mjs').read_text()
    s=change(s,'// Public development only. One model. No adapters, training, or tool calls.',
             "import {play} from './run.mjs';\nimport {switchboard} from './bind.mjs';")
    s=change(s,"'e3e4d0d3692926fa70709617d5b6e0ed3759a81f1d7e54d49f06865c218e8e52'","'"+INPUT+"'")
    s=change(s,'run_name=open_desk','run_name=two_skills')
    s=change(s,'eval_dataset_paths=open_desk','eval_dataset_paths=two_skills')
    s=change(s,'  let position=0,',"""  assert.equal(sequence,'0');
  const board=await switchboard(device,'sha256:'+sha(raw),log,'"""+digest(root/'registry.json')+"""');
  let position=0,""")
    s=change(s,'qkv(rec,layer,slot,n,p){','qkv(rec,layer,slot,n,p,list){')
    s=change(s,'assert.equal(p,position);calls++;','assert.equal(p,position);calls++;board.apply(rec,step,n,list);')
    s=s[:s.index('  async function prepare(')]+s[s.index('  async function probe('):]
    s=s[:s.index('  // Discard only the temporary')]+RANK+s[s.index("    await reset();await audit('after');"):]
    s=change(s,"    await pipe.unload();","    await board.clear();await pipe.unload();")
    (root/'study.mjs').write_text(s)
    for name in ('study.mjs','bind.mjs','run.mjs','session.mjs','scheduler.js'):
        subprocess.run(['node','--check',root/name],check=True)
    pin(root,names)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    worker(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
