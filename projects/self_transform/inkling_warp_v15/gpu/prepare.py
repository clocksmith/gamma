"""Instrument a disposable, pinned Doppler source archive. No installation."""
import hashlib
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
if root.name!='doppler' or (root/'.git').exists() or (root/'st15.mjs').exists():
    raise SystemExit('Use a fresh Doppler git archive without a checkout')
for line in (here/'DOPPLER.sha256').read_text().splitlines():
    digest,p = line.split()
    if hashlib.sha256((root/p).read_bytes()).hexdigest()!=digest:
        raise SystemExit('unexpected revision '+p)


def patch(file, *pairs):
    p=root/'src'/file
    body=p.read_text()
    for before,after in pairs:
        if body.count(before)!=1:
            raise ValueError((file,before))
        body=body.replace(before,after)
    p.write_text(body)


# No partially loaded layer is allowed to execute. Nonresident expert banks
# are not replaced by synthetic data. Their references are null.
begin='async function loadPackedBytesBuffer(ctx, name) {'
patch('loader/inkling2-loop-loader.js',
      (begin,begin+'''
  if (!globalThis.study.includes(Number(name.split('.')[2]))) return null;
  await getDevice().queue.onSubmittedWorkDone();
  globalThis.study.guard();'''))

text='inference/pipelines/text/'
start='    for (let i = 0; i < schedule.steps.length; i += 1) {'
end='    // 3. Final depth-residual readout'
patch(text+'execution/schedule-executor.js',
      (start,'''    const cut = globalThis.study;
    if (cut.begin > 0) {
      [hiddenBuffer,...blockStates] = cut.incoming(startPos,numTokens);
      if (cut.begin === 6) {
        preLoopHidden = hiddenBuffer;
        preLoopBlockStates = blockStates.slice();
        numPreLoopBlocks = preLoopBlockStates.length;
      }
    }
    cut.mark(recorder,0,startPos,numTokens);
    for (let i = cut.begin; i < cut.end; i++) {'''),
      ("      const step = schedule.steps[i];",'''      const step = schedule.steps[i];
      if (!cut.includes(step.weightLayerId)) throw new Error('unstaged layer');'''),
      (end,'''    cut.mark(recorder,1,startPos,numTokens);
    if (cut.end < 48) {
      cut.outgoing(recorder,startPos,numTokens,[hiddenBuffer,...blockStates]);
      releaseOwnedExcept(hiddenBuffer);
      return hiddenBuffer;
    }
'''+end))

# The included stages all run the same projection order. Three distinct
# normalized inputs, one dispatch, no change to clipping and convolutions.
path=text+'loop/loop-layer-executor.js'
body=(root/'src'/path).read_text()
q,k,v=[next(line for line in body.splitlines() if 'const '+f+'Raw = track((await doMatmul(' in line)
       for f in 'qkv']
patch(path,(k,''),(v,''),(q,'\n'.join([q,k,v,'''    globalThis.study.qkv(recorder,weightLayerId,numTokens,
       [qNormed,kNormed,vNormed,qRaw,kRaw,vRaw]);'''])))
original=(root/'tools/bench-inkling-rollback.js').read_text()
utils=original[original.index('function gttPath('):original.index('async function main()')]
main=(here/'stage.mjs').read_text().replace('// DOPPLER_COUNTERS',utils)
(root/'st15.mjs').write_text(main)
shutil.copyfile(here/'rank1.wgsl',root/'rank1.wgsl')
