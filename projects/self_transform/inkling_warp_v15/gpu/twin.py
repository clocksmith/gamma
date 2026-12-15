"""Give a private staged installation a counterbalanced second cache."""
import hashlib
import sys
from pathlib import Path

root=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
if root.name!='doppler' or (root/'.git').exists() or (root/'twin.mjs').exists():
    raise SystemExit('Use the disposable archive after prepare.py')


def source(p, sha):
    if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:
        raise SystemExit('different start '+str(p))
    return p.read_text()


schedule=root/'src/inference/pipelines/text/execution/schedule-executor.js'
s=source(schedule,'efd33cfddb4abe584a157182671645d33bb014496deee52aa5199f45107d2ae9')
func='export async function executeFixedLoopSchedule(initialHiddenBuffer, numTokens, startPos, context, options = {}) {'
assert s.count(func)==1
s=s.replace(func,func+'''
  const run=(ctx)=>single(initialHiddenBuffer,numTokens,startPos,ctx,options);
  if (!globalThis.study.duo) return run(context);
  return globalThis.study.duo(context,startPos,numTokens,run);
}

async function single(initialHiddenBuffer, numTokens, startPos, context, options) {''')

a=source(root/'st15.mjs','270c1787bff8022fd3d798ec85136e4d29eb49d44b5363c49b2156ab31cb37f2')
a=a[:a.index('  const qs=device.createQuerySet')] + (here/'duo.js.in').read_text() + a[a.index('  const manifest=parseManifest'):]
a=a[:a.index('  const evidence={};')]+(here/'trials.js.in').read_text()+a[a.index('    await pipe.unload();'):]
a=a.replace("run_name=st15_gpu ","run_name=st15_twin ")
(root/'twin.mjs').write_text(a)
schedule.write_text(s)
