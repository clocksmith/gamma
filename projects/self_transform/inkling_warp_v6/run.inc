 const mode=process.argv[3],D=2304;
 const token=s=>{const a=session.advanced.tokenizeText(s);assert.equal(a.length,1);return a[0]};
 const Y=token('YES'),N=token('NO');
 let head,device,hidden,last,got=false;
 const setup={Y,N};
 async function get(b,off,n){
   const out=device.createBuffer({size:n,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
   const c=device.createCommandEncoder();c.copyBufferToBuffer(b,off,out,0,n);
   device.queue.submit([c.finish()]);await out.mapAsync(GPUMapMode.READ);
   const bytes=Buffer.from(out.getMappedRange().slice(0));out.unmap();out.destroy();return bytes;
 }
 const unpack=(buf,dtype)=>Array.from({length:D},(_,i)=>dtype==='f16'?half(buf.readUInt16LE(2*i)):buf.readFloatLE(4*i));
 function half(u){
   const e=(u>>10)&31;
   assert(e!==31);
   return (u&32768?-1:1)*(e?(1024+(u&1023))*2**(e-25):(u&1023)*2**-24);
 }
 globalThis.readProjection=async (dev,input,w,dt,rows,layout,width)=>{
   if(!head){
     device=dev;head=w;
     Object.assign(setup,{size:w.size,usage:w.usage,dt,width,layout,ht:input.dtype,rows,independent:globalThis.inputWeights.buffer!==w});
     log({type:'layout',...setup});
     assert(setup.independent&&dt==='f16'&&width===D&&w.size>=2*D*200058);
     assert.equal(layout,'row');assert(w.usage&GPUBufferUsage.STORAGE);
   }
   assert(head===w&&rows===1&&['f16','f32'].includes(input.dtype));
   hidden=await get(input.buffer,0,D*(input.dtype==='f16'?2:4));
 };
 globalThis.logitHook=(a,n,t)=>{assert(t.length===1&&t[0]===Y);last=[a[Y],a[N]]};
 async function infer(messages){
   guard();hidden=last=null;await session.resetGenerationState();
   const time=performance.now();
   const r=await session.scoreTargetSequence({messages,target:'YES',maxSeqLen:512},{signal});
   await access.settle();guard();assert.equal(access.outOfMemory().count,0);
   assert(last&&hidden&&r.tokenCount===1&&r.promptTokenCount<512);
   return {ms:performance.now()-time,tokens:r.promptTokenCount,scores:last,answer:last[0]>last[1]?'YES':'NO'};
 }
 async function rows(){return Promise.all([Y,N].map(k=>get(head,k*2*D,2*D)))}
 async function stamps(){const pair=await rows();return pair.map(b=>{const h=hash(b);b.fill(0);return h})}
 const sample=[{role:'system',content:'Answer YES or NO.'},{role:'user',content:'Is the moon larger than this marble?'}];
 const warm=await infer(sample);
 const root=await stamps();
 log({type:'base',root,warm});
