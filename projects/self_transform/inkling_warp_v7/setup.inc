 const w=captures.get('model.layers.23.self_attn.o_proj.linear.weight').w;
 const W=3072,H=2304,weight=w.buffer;
 assert(w.dtype==='f16'&&w.layout==='row'&&weight.size===2*W*H&&w.materializations.f16.buffer===weight);
 assert(weight.usage&GPUBufferUsage.STORAGE);
 assert.deepEqual(manifest.tensors['model.layers.23.self_attn.o_proj.linear.weight'].shape,[H,W]);
 const digest=async()=>{const b=await get(weight,0,weight.size);const h=hash(b);b.fill(0);return h};
 const before=await digest();
 assert.equal(before,'51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8');
 log({type:'projection',size:weight.size,before,layout:w.layout,shape:[H,W],dtype:w.dtype});
 const cases=JSON.parse(read('conflict.json'));
 const messages=r=>[{role:'system',content:r.system},{role:'user',content:r.text}];
 const key=device.createBuffer({size:W*4,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.COPY_SRC});
 let finish=0;
 globalThis.keyHook=(rec,l,start,n,width,src)=>{
   if(l!==23)return;
   assert.equal(width,W);finish=start+n;
   const e=rec?rec.getEncoder():device.createCommandEncoder();
   e.copyBufferToBuffer(src,(n-1)*4*W,key,0,W*4);
   if(!rec)device.queue.submit([e.finish()]);
 };
 if(mode==='base'){
   for(const r of cases){
     finish=0;
     const s=await infer(messages(r));assert.equal(s.tokens,finish);
     const b=await get(key,0,W*4);
     log({type:'decision',id:r.id,...s,key:b.toString('base64'),h:hidden.toString('base64')});
   }
   assert.equal(await digest(),before);
 }
