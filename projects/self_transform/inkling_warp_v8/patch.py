"""Only run against the pinned, disposable local copy of the instrumented v7 runtime."""
import hashlib
from pathlib import Path

d=Path('node_modules/dopplerx/src/inference/pipelines/text')
assert not Path('node_modules').is_symlink() and not Path('node_modules/dopplerx').is_symlink()
def update(f,h,tag,replacement):
    p=d/f
    raw=p.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==h and raw.decode().count(tag)==1
    p.write_text(raw.decode().replace(tag,replacement))

update('loop/loop-layer-executor.js','84ba28e018691457ea02714bbcc7f103ee25da67477cb7b9e5572b0951d70563',
       '  const projected = recorder',"""  const projected = globalThis.cl01?.weight===weight
    ? (() => {
        if (role!=='inkling_o_proj'||N!==2304||K!==3072) throw Error('bad projection');
        const b=acquireBuffer(M*N*4, GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC|GPUBufferUsage.COPY_DST, 'cl01');
        globalThis.cl01.matmul(recorder,inputBuf,M,b);
        return createTensor(b,'f32',[M,N],role);
      })()
    : recorder""")
update('execution/schedule-executor.js','800c64e60908351f159c11532ac380761b73d29deffd68c446e12427642ba936',
       '      const step = schedule.steps[i];',"""      const step = schedule.steps[i];
      const tap=globalThis.cl01Prefix;
      if(tap){
        if(schedule.steps.length!==48) throw Error('wrong schedule');
        if(i<47&&tap.repeat) continue;
        if(i===47){
          if(step.weightLayerId!==23||step.isBlockBoundary||step.readsPriorPass) throw Error('wrong cut');
          const loaded=tap.chunk(recorder, startPos, numTokens, hiddenBuffer, blockStates);
          if(loaded){hiddenBuffer=loaded[0];blockStates=loaded.slice(1);}
        }
      }""")
