 const tag=Buffer.alloc(28);tag.write('EX06');tag.write(pin.slice(0,32),4,16,'hex');
 tag.writeUInt32LE(Y,20);tag.writeUInt32LE(N,24);
 const encode=mask=>{const b=Buffer.concat([tag,mask]);return Buffer.concat([b,Buffer.from(hash(b).slice(0,32),'hex')])};
 const shader=device.createShaderModule({code:read('exchange.wgsl').toString()});
 const pipe=await device.createComputePipelineAsync({layout:'auto',compute:{module:shader,entryPoint:'exchange'}});
 const masks=device.createBuffer({size:D/8,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST});
 const group=device.createBindGroup({layout:pipe.getBindGroupLayout(0),entries:[
 ...[Y,N].map((k,binding)=>({binding,resource:{buffer:head,offset:k*2*D,size:2*D}})),{binding:2,resource:{buffer:masks}}]});
 async function swap(p){
   const t=performance.now();assert.equal(p.length,332);
   const mask=p.subarray(28,316);assert.deepEqual(p,encode(mask));
   device.queue.writeBuffer(masks,0,mask);
   const c=device.createCommandEncoder(),pass=c.beginComputePass();
   pass.setPipeline(pipe);pass.setBindGroup(0,group);pass.dispatchWorkgroups(18);pass.end();
   device.queue.submit([c.finish()]);await device.queue.onSubmittedWorkDone();
   const dispatchMs=performance.now()-t,sha=await stamps();
   return {sha,dispatchMs,verifiedMs:performance.now()-t};
 }
 const all=encode(Buffer.alloc(288,255));
 const apply=await swap(all);assert.deepEqual(apply.sha,[...root].reverse());
 const flipped=await infer(sample);
 const undo=await swap(all);assert.deepEqual(undo.sha,root);
 const restored=await infer(sample);
 log({type:'smoke',apply,flipped,undo,restored});
 assert.deepEqual(flipped.scores,[...warm.scores].reverse());assert.deepEqual(restored.scores,warm.scores);
