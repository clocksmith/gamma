"""For the isolated warm study, reset the sequence immediately before restoring it."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

root=Path(sys.argv[1]).resolve()
gpu=Path(__file__).resolve().parent
assert root.name=='doppler' and root.parent.name.startswith('warm') and not (root/'.git').exists()
for manifest in ('WARM-FIX','WARM'):
    for h,name in map(str.split,(gpu/(manifest+'.sha256')).read_text().splitlines()):
        assert sha256((root/name).read_bytes()).hexdigest()==h,name
generator=root/'src/inference/pipelines/text/generator/generator.js'
assert sha256(generator.read_bytes()).hexdigest()=='5196d7c15104d889876c28437c2deb436e37c05e79abe7ab28013800df53a6f4'


def change(text,a,b):
    assert text.count(a)==1,a
    return text.replace(a,b)


# The reset hook is synchronous and precedes the first isGenerating=true.
entry="""  const clearSequence=gen._resetReplayPrefillRuntimeState;
  let pendingPrefix=null;
  gen._resetReplayPrefillRuntimeState=function(...args){
    if(!pendingPrefix)return clearSequence.apply(this,args);
    const snap=pendingPrefix;
    pendingPrefix=null;
    assert.equal(this,gen);
    assert(!state.isGenerating);
    assert.equal(state.currentSeqLen,snap.n);
    assert.equal(state.kvCache.currentSeqLen,snap.n);
    assert.equal(state.kvCache.totalTokensSeen,snap.n);
    assert([...state.loopSession.slotSeqLens].every(x=>x===snap.n));
    assert.equal(position,snap.n);
  };
"""
run=(root/'warm-fix.mjs').read_text()
mark='  async function request(arm,index,round,order){'
run=change(run,mark,entry+mark)
run=change(run,'const bindEnd=now(),ids=snap.restore(item.ids,key(arm));',
           '''const bindEnd=now();
    assert.equal(pendingPrefix,null);
    clearSequence.call(gen);
    const ids=snap.restore(item.ids,key(arm));''')
run=change(run,'    const restoreEnd=now();','    pendingPrefix=snap;\n    const restoreEnd=now();')
run=change(run,'    assert.deepEqual(result.inputTokenIds,ids);',
           '    assert.equal(pendingPrefix,null);\n    assert.deepEqual(result.inputTokenIds,ids);')
guard=change((root/'warm-fix-guard.mjs').read_text(),"'warm-fix.mjs'","'warm-entry.mjs'")
for name,value in (('warm-entry.mjs',run),('warm-entry-guard.mjs',guard)):
    file=root/name
    with file.open('x') as f:f.write(value)
    subprocess.run(['node','--check',file],check=True)
    print(sha256(file.read_bytes()).hexdigest(),name,sep='  ')
