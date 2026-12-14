// Parse and create both compute pipelines against the Dawn Null backend only.
import {pathToFileURL} from 'node:url';
import {readFileSync} from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
const {globals,create}=await import(pathToFileURL(path.resolve(process.env.WEBGPU_DIR,'index.js')));
Object.assign(globalThis,globals);
const nullGpu=create(['backend=null']);
const adapter=await nullGpu.requestAdapter();
assert(adapter);
const device=await adapter.requestDevice();
try {
  device.pushErrorScope('validation');
  const mod=device.createShaderModule({code:readFileSync('gqa12.wgsl','utf8')});
  const notes=(await mod.getCompilationInfo()).messages;
  for (const q of notes) console.log(q.lineNum,q.linePos,q.type,q.message);
  assert(notes.every(q=>q.type!=='error'));
  for(const entryPoint of ['preflight','commit']){
    await device.createComputePipelineAsync({layout:'auto',compute:{module:mod,entryPoint}});
  }
  assert.equal(await device.popErrorScope(),null);
  console.log('Null backend validated both entry points. No dispatch.');
} finally {device.destroy();}
