"""Resume only after verifying the loader materializes a single aliased primary."""

from pathlib import Path

p = (
    Path("generate.mjs")
    .read_text()
    .replace("hash(read('generate.mjs'))", "hash(read('projected.mjs'))")
)
p = p.replace(
    "async function replace(label){",
    """const startup=new Map();
async function inspectGPU(w,dev){
 assert(w.buffer.usage & GPUBufferUsage.COPY_SRC);
 const size=w.buffer.size;
 const copy=dev.createBuffer({size,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST});
 const encoder=dev.createCommandEncoder();
 encoder.copyBufferToBuffer(w.buffer,0,copy,0,size);
 dev.queue.submit([encoder.finish()]);
 await copy.mapAsync(GPUMapMode.READ);
 const result=hash(new Uint8Array(copy.getMappedRange()));
 copy.unmap();copy.destroy();
 return result;
}
async function replace(label){
 const actual={},changed=[];""",
)
p = p.replace(
    "  assert.equal(Object.keys(w.materializations??{}).length,0);",
    """  assert.deepEqual(Object.keys(w.materializations),['f16']);
  assert.equal(w.materializations.f16.buffer,w.buffer);
  assert.equal(w.materializations.f16.layout,'row');
  if(!startup.has(name))startup.set(name,await inspectGPU(w,dev));""",
)
p = p.replace(
    "  if(++c%4===0)await dev.queue.onSubmittedWorkDone();",
    """  const got=await inspectGPU(w,dev);
  assert.equal(got,hash(new Uint8Array(arr.buffer,arr.byteOffset,arr.byteLength)));
  if(got!==startup.get(name))changed.push(name);
  actual[name]=got;
  if(++c%4===0)guard();""",
)
p = p.replace(
    " log({type:'upload',label,sha:dig.digest('hex'),count:c});",
    """ log({type:'upload',label,sha:dig.digest('hex'),count:c,actual,changed});
 if(!label)assert.equal(changed.length,0);""",
)
Path("projected.mjs").write_text(p)
