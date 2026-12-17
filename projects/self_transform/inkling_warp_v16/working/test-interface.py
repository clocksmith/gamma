"""Exercise the built worker and scheduler without opening a model. Synthetic data only."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
from splice import HERE,replace,engine


def exercise(worker,temp):
    # Borrow the synthetic layout from the shared-history unit test.
    text=(HERE.parent/'branch/test-pages.mjs').read_text()
    start=text.index('globalThis.GPUMapMode')
    stop=text.index('const sign=')
    layout=text[start:stop]
    layout=replace(layout,"i%6===5?120:8+(i%4)*2","i%6===5?8192:1024")
    pre="""import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {run} from './worker.mjs';
import {branches} from './simulator.mjs';
const sha=x=>createHash('sha256').update(x).digest('hex');
const key=x=>sha(JSON.stringify(x));
const modelID='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
const pack=JSON.parse(readFileSync(process.argv[2]));
const events=[];
const log=(event,record)=>events.push({event,...record});
"""
    host=(HERE.parent/'book/test-worker.mjs').read_text()
    fake=host[host.index('  const choose='):host.index('  const cache=')]
    post="""
let tokens=[],prefix=0,pending=null;
const reset=async()=>{clear();tokens=[];prefix=0;};
const restore=async(s,check=false)=>{
  clear();
  await s.snap.restore(s.ids,s.ticket);
  if(check)assert.equal(history(),s.snap.signature);
  tokens=s.ids.slice();prefix=tokens.length;
};
const cache=async(ids,header)=>{
  assert.deepEqual(ids,tokens);
  const ticket=key([ids,header]);
  return {ids:ids.slice(),ticket,snap:await shelf.capture(ids,ticket,header[1]==='chat')};
};
const push=async ids=>{tokens.push(...ids);roll(ids);};
const stats=n=>{
  assert.equal(n,tokens.length-prefix);
  return {visits:48*n,routes:key(tokens)};
};
const probe=async(h,d,arm,s,phase)=>{
  await restore(s,true);
  const report=[key(tokens)];log('recall',{phase,report});return report;
};
await run({identity:'sha256:'+modelID,pack,log,stats,reset,push,restore,choose,cache,probe,
  shelf:shelf.stats,deviceReader,mem:()=>({}),activity:()=>0,out:process.cwd()});
const find=tag=>events.filter(x=>x.event===tag);
const n=pack.mode==='smoke'?2:20;
assert.equal(find('settled').length,pack.cases.length+n);
assert.equal(find('feedback').length,pack.cases.length+n);
assert.equal(find('oneReady')[0].files.writes,pack.feedback.length);
assert.equal(find('oneReady')[0].files.reads,pack.cases.length+1);
assert.equal(find('dropped')[0].files.files,n-1);
assert.equal(find('unlinked')[0].files.files,0);
assert.equal(find('released')[0].retained.bufferBytes,0);
assert.equal(buffers,0);
console.log(n,'jobs,',find('settled').length,'synthetic calls, all released.');
"""
    path=worker/'worker/doppler'
    (temp/'worker.mjs').write_text("export {run} from "+repr((path/'review.mjs').as_uri())+";\n")
    source=engine((HERE.parent/'branch/pages.mjs').read_bytes())
    assert source==(path/'pages.mjs').read_bytes()
    src=source.decode()
    # On non-Linux, procfs does not exist. No measurements are read or saved here.
    if sys.platform!='linux':
        src=src[:src.index('function usage()')]+'function usage(){return null;}\n'+src[src.index('function shelfFile('):]
    (temp/'simulator.mjs').write_text(src)
    (temp/'exercise.mjs').write_text(pre+layout+fake+post)
    subprocess.run(['node','exercise.mjs',str(worker/'inputs.json')],cwd=temp,check=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    for argv in sys.argv[1:]:
        with TemporaryDirectory(prefix='mock-history-') as tmp:
            exercise(Path(argv).resolve(),Path(tmp))
