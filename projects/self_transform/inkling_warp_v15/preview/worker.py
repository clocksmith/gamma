"""Add last-token observation to an isolated, full-route, pinned Doppler worker."""
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'language'))
from assemble import files, scheduler, pin, change

REVIEW='177a3e6c218dae11f7c58efdb12ef19d736f4219fb0784c28a2614e1ca4730c6'
SUPPORT='ca31d38b4cad8c2e2891acd867dc19e919c61b6550f75d884c7d559fcfe1a534'


def worker(root,repo):
    assert not (root/'.git').exists() and root.name=='doppler'
    names=files(root)+scheduler(root,repo)
    for src in [ROOT/'../language/session.mjs',ROOT/'review.mjs',ROOT/'states.mjs',ROOT/'retrieve.mjs']:
        with (root/src.name).open('xb') as handle: handle.write(src.read_bytes())
        names.append(src.name)
    path=root/'src/inference/pipelines/text/execution/schedule-executor.js'
    s=path.read_text()
    s=change(s,'      hiddenBuffer = nextHidden;', '''      hiddenBuffer = nextHidden;
      cut.capture(recorder,i+1,hiddenBuffer,startPos,numTokens,hiddenSize);''')
    s=change(s,'    releaseOwnedExcept(outputHidden);','''    if (!finalInputQuery) throw Error('Missing final readout');
    cut.capture(recorder,49,outputHidden,startPos,numTokens,hiddenSize);
    releaseOwnedExcept(outputHidden);''')
    path.write_text(s)
    s=(root/'study.mjs').read_text()
    s=change(s,'// Public development only. One model. No adapters, training, or tool calls.',
             "import {watch} from './states.mjs';\nimport {run} from './review.mjs';")
    s=change(s,"'e3e4d0d3692926fa70709617d5b6e0ed3759a81f1d7e54d49f06865c218e8e52'",
             f"({{0:'{REVIEW}',1:'{SUPPORT}'}})[sequence]")
    s=change(s,'run_name=open_desk','run_name=answer_preview')
    s=change(s,'eval_dataset_paths=open_desk','eval_dataset_paths=answer_preview')
    s=change(s,'  globalThis.study={begin:0', '''  assert.equal(pack.mode,sequence==='0'?'review':'support');
  const deviceReader=watch(device);
  globalThis.study={capture:deviceReader.capture,begin:0''')
    s=s[:s.index('  async function prepare(')]+s[s.index('  async function probe('):]
    s=s[:s.index('  // Discard only the temporary')]+'''  try{
    await run({identity:'sha256:'+sha(raw),pack,out,reset,restore,push,choose,cache,
               log,mem,stats,probe,activity,deviceReader});
'''+s[s.index("    await reset();await audit('after');"):]
    s=change(s,"    await pipe.unload();","    deviceReader.destroy();await pipe.unload();")
    (root/'study.mjs').write_text(s)
    for name in ('study.mjs','review.mjs','retrieve.mjs','states.mjs','session.mjs','scheduler.js',path):
        subprocess.run(['node','--check',root/name],check=True)
    pin(root,names)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    worker(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
