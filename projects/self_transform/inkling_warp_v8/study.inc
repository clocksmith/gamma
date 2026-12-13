 // The original pre-edit records are captured before the sole lattice conversion.
 const rawById=new Map(rawScores.map(v=>[v.id,v]));
 const qById=new Map();
 for(const r of cases){
   const v=await query(r);
   if(r.part==='fit')log({type:'qfit',id:r.id,...v});
   qById.set(r.id,v);
 }
 assert.equal(qById.size,cases.length);
 // Reset state for every scoring request. Oracle always supplies t.
 const prepared=new Map();
 async function toggle(id){
   const data=adapters[id],checksum=sha(data),name='cl01-'+checksum.slice(0,16);
   const start=tick();
   if(!prepared.has(id)){
     const spec={id:name,name,version:'0.1.0',baseModel:model.id,rank:1,alpha:1,
       targetModules:['o_proj'],weightsFormat:'safetensors',
       weightsPath:'https://training.invalid/'+checksum+'/adapter_model.safetensors',
       weightsSize:data.length,checksum,checksumAlgorithm:'sha256'};
     const handle=await session.prepareLoRA(spec,{signal,weightsLayout:'peft',
       fetchUrl:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength)});
     prepared.set(id,handle);
   }
   const at=tick();
   await session.activatePreparedLoRA(prepared.get(id));assert.equal(session.activeLoRA,name);
   return {checksum,bytes:data.length,prepare:at-start,toggle:tick()-at};
 }
 const winners={};
 const beginArm=async(id,lora)=>{
   await session.resetGenerationState();guard();
   const v=lora?await toggle(id):await change(id,false);
   log({type:'on',id,...v});
 };
 const endArm=async(id,lora)=>{
   await session.resetGenerationState();guard();
   let v;
   if(lora){
     const at=tick();await session.unloadLoRA();assert(!session.activeLoRA);
     v={toggle:tick()-at,state:await gpuEdit.digest(),verifiedMs:tick()-at};
     assert.equal(v.state,initial);
   }else v=await change(id,true);
   log({type:'off',id,...v});
 };
 for(const t of bands){
   for(const arm of ['fp','q'])for(const r of dev(t)){
     const {scores,answer,ms,tokens,cached}=(arm==='fp'?rawById:qById).get(r.id);
     log({type:'eval',arm,t,id:r.id,scores,answer,ms,tokens,cached});
   }
   for(const arm of [...ops.modes,'lora']){
     const lora=arm==='lora';
     let min=Infinity,winner;
     for(const sign of [1,-1]){
       const id=t+'/'+arm+'/'+sign;
       await beginArm(id,lora);
       let loss=0;
       for(const r of train(t)){
         const v=await query(r);assert(v.cached);
         const [a,b]=v.scores;
         loss+=Math.log1p(Math.exp((a-b)*(r.gold==='YES'?-1:1)))/8;
         log({type:'fit',arm,sign,t,id:r.id,...v});
       }
       if(loss<min){min=loss;winner=id}
       await endArm(id,lora);
     }
     winners[t+'/'+arm]=winner;
     log({type:'selection',t,arm,winner,loss:min});
   }
 }
 const chain=bands.map(t=>winners[t+'/sine']);
 let transitions=0;
 for(let cycle=0;cycle<20;cycle++)for(const goal of [[chain[0]],[chain[1]],[chain[0],chain[2]],[chain[3]],[]]){
   const st=tick(),events=[];
   while(stack.length)events.push(await change(stack.at(-1),true));
   for(const id of goal)events.push(await change(id,false));
   const ms=tick()-st;
   assert.deepEqual(stack,goal);
   log({type:'switch',cycle,idx:transitions++,goal,events,ms});
 }
 assert.equal(transitions,100);
 assert.equal(await gpuEdit.digest(),initial);
 assert.deepEqual((await query(probe,false,true)).scores,qReplay.scores);
 for(const t of bands){
   for(const arm of [...ops.modes,'lora']){
     const lora=arm==='lora',id=winners[t+'/'+arm];
     await beginArm(id,lora);
     for(const r of dev(t)){
       const v=await query(r);assert(v.cached);
       log({type:'eval',t,arm,id:r.id,...v});
     }
     // One fresh full path with the edit active per specialist and family.
     const r=dev(t)[0],direct=await query(r,false,true),reused=await query(r);
     assert.deepEqual(direct.scores,reused.scores);
     log({type:'parity',t,arm,id:r.id,direct,reused});
     await endArm(id,lora);
   }
   for(const r of dev(t)){
     const ctx=retrieval(r,train(t)),v=await query(ctx,false,true);
     log({type:'eval',t,arm:'retrieve',id:r.id,demos:ctx.demonstrations,...v});
   }
 }
 for(const handle of prepared.values())handle.release();
 assert.deepEqual((await query(probe,false,true)).scores,qReplay.scores);
 assert.equal(await gpuEdit.digest(),initial);
 assert.equal(access.outOfMemory().count,0);guard();
 log({type:'complete',workspace,calls:gpuEdit.calls(),initial,transitions});
