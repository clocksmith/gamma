import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

export async function kernel(device){
  const code=readFileSync('compact.wgsl','utf8');
  const module=device.createShaderModule({code});
  const issues=await module.getCompilationInfo();
  const errors=issues.messages.filter(x=>x.type==='error');
  assert.equal(errors.length,0,errors.map(x=>x.message).join('\n'));
  const pipeline=await device.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'edit'}});
  const B=GPUBufferUsage;
  function make(size,usage){return device.createBuffer({size,usage});}
  function storage(bytes){
    const b=make(bytes.byteLength,B.STORAGE|B.COPY_SRC|B.COPY_DST);
    device.queue.writeBuffer(b,0,bytes);
    return b;
  }
  const command=make(16,B.UNIFORM|B.COPY_DST),error=storage(new Uint32Array(1));
  const staging=make(4,B.MAP_READ|B.COPY_DST);
  async function dispatch(state,terms,gain,sign,write,kind=0){
    assert([-1,0,1].includes(sign)&&Number.isFinite(gain)&&gain>=0);
    const {codes,view,scales}=state;
    const rows=scales.size/4;
    assert.equal(codes.size,rows*3072*2);
    assert.equal(view.size,codes.size);
    assert.equal(terms.size,(rows+3072)*4);
    const bytes=Buffer.alloc(16);
    bytes.writeFloatLE(gain);bytes.writeInt32LE(sign,4);bytes.writeUInt32LE(2*kind+Number(write),8);bytes.writeUInt32LE(rows,12);
    device.queue.writeBuffer(command,0,bytes);
    const group=device.createBindGroup({layout:pipeline.getBindGroupLayout(0),
      entries:[codes,view,scales,terms,command,error].map((buffer,binding)=>({binding,resource:{buffer}}))});
    const enc=device.createCommandEncoder();
    enc.clearBuffer(error);
    const pass=enc.beginComputePass();
    pass.setPipeline(pipeline);pass.setBindGroup(0,group);pass.dispatchWorkgroups(rows*12);pass.end();
    enc.copyBufferToBuffer(error,0,staging,0,4);
    device.queue.submit([enc.finish()]);
    await staging.mapAsync(GPUMapMode.READ);
    const bad=new Uint32Array(staging.getMappedRange())[0];
    staging.unmap();
    if(bad)throw new RangeError('unsafe Q16 edit');
  }
  return {storage,dispatch,close(){for(const b of [command,error,staging])b.destroy()}};
}
