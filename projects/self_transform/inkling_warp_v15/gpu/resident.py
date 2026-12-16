"""Build an isolated full-depth Doppler with one paged arena. No service edits."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys

root=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
if root.name!='doppler' or (root/'.git').exists() or (root/'st15.mjs').exists():
    raise SystemExit('Expected a new Doppler source archive')
subprocess.run([sys.executable,'-B',here/'prepare.py',root],check=True)


def replace(path,*pairs):
    p=root/'src'/path
    s=p.read_text()
    for before,after in pairs:
        if s.count(before)!=1:
            raise ValueError((path,before))
        s=s.replace(before,after)
    p.write_text(s)


replace('loader/inkling2-loop-loader.js',
        ("!globalThis.study.includes(Number(name.split('.')[2]))",
         "!globalThis.study.hot(Number(name.split('.')[2]))"),
        ('    moe: {\n      routerWeight,','    moe: {\n      studyLayer:layerIdx,\n      routerWeight,'))
replace('gpu/kernels/inkling-ops.js',(
    '    await dispatchInklingExpertMatmul(\n      target,\n      inputBuf,',
    '''    if (!globalThis.study.hot(moeWeights.studyLayer)) {
      moeWeights = await globalThis.study.page(recorder,moeWeights,indicesBuf,numTokens,topK);
    }
    await dispatchInklingExpertMatmul(
      target,
      inputBuf,'''))
replace('inference/pipelines/text/loop/loop-layer-executor.js',
        ('globalThis.study.qkv(recorder,weightLayerId,numTokens,',
         'globalThis.study.qkv(recorder,weightLayerId,stateSlotId,numTokens,startPos,'))
src=(root/'tools/bench-inkling-rollback.js').read_text()
utils=src[src.index('function gttPath('):src.index('async function main()')]
main=(here/'paged.mjs').read_text()
assert main.count('// DOPPLER_COUNTERS')==1
(root/'paged.mjs').write_text(main.replace('// DOPPLER_COUNTERS',utils))
shutil.copyfile(here/'pages.mjs',root/'pages.mjs')
for name in ['pages.mjs','paged.mjs','rank1.wgsl','src/loader/inkling2-loop-loader.js',
             'src/gpu/kernels/inkling-ops.js','src/gpu/command-recorder.js',
             'src/inference/pipelines/text/loop/loop-layer-executor.js',
             'src/inference/pipelines/text/execution/schedule-executor.js']:
    if name.endswith(('.js','.mjs')):
        subprocess.run(['node','--check',root/name],check=True)
    print(hashlib.sha256((root/name).read_bytes()).hexdigest(),name,sep='  ')
