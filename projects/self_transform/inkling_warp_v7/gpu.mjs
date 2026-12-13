import assert from 'node:assert/strict';
import fs from 'node:fs';
import {phases,decode} from './curve.mjs';

export async function kernel(device,weight,direction,get,pin){
 const allocate=array=>{
   const b=device.createBuffer({size:array.byteLength,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC});
   device.queue.writeBuffer(b,0,array);return b;
 };
 const tmp=allocate(new Int32Array(67)),flag=allocate(new Int32Array(1));
 const buffers=[weight,tmp,allocate(phases),allocate(direction),flag];
 const module=device.createShaderModule({code:fs.readFileSync('lift.wgsl','utf8')});
 const pipe=await device.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'lift'}});
 const group=device.createBindGroup({layout:pipe.getBindGroupLayout(0),entries:buffers.map((b,binding)=>({binding,resource:{buffer:b}}))});
 return async (packet,inv)=>{
  const t=performance.now();
  const {f}=decode(pin,packet);
  const params=new Uint32Array(67);
  new Uint8Array(params.buffer).set(packet.subarray(32,288));
  params[64]=f;params[65]=Number(inv);
  device.queue.writeBuffer(flag,0,new Int32Array([0]));
  for(const commit of [0,1]){
   params[66]=commit;
   device.queue.writeBuffer(tmp,0,params);
   const e=device.createCommandEncoder(),pass=e.beginComputePass();
   pass.setPipeline(pipe);pass.setBindGroup(0,group);pass.dispatchWorkgroups(1152);
   pass.end();device.queue.submit([e.finish()]);
   assert.equal((await get(flag,0,4)).readUInt32LE(),0,'range');
  }
  return performance.now()-t;
 };
}
