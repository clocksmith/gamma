 const ops=await import('./lift.mjs'),{engine}=await import('./device.mjs');
 const sha=ops.sha;
 const {factors,calibrate,peft,retrieval}=await import('./fit.mjs');
 const bands=['schema','policy','time','missing'];
 const tick=()=>performance.now();
 const checksum=(q,s)=>ops.sha(q,s);
 const train=t=>cases.filter(r=>r.t===t&&r.part==='fit');
 const dev=t=>cases.filter(r=>r.part==='dev'&&(r.t===t||r.t==='retain'));
 const screen=read('raw1.jsonl').toString().trim().split('\n').map(JSON.parse);
 const fitRecords=screen.filter(v=>v.type==='decision');
 const baseKey=r=>{
   const a=fitRecords.find(v=>v.id===r.id);
   const key=new Float32Array(Uint8Array.from(Buffer.from(a.key,'base64')).buffer);
   assert.equal(key.length,W);return {key,y:r.gold==='YES'?1:-1};
 };
 const cache=new Map();
 let workspace=0;
 function tap(r,save){
   const id=sha(JSON.stringify(messages(r)));
   if(!save&&!cache.has(id))return null;
   if(save){assert(!cache.has(id));cache.set(id,new Map())}
   const map=cache.get(id);
   return {repeat:!save,chunk(rec,start,n,h,blocks){
     if(!save){const obj=map.get(start);assert(obj&&obj.n===n);return obj.copies}
     assert(!map.has(start));
     const e=rec?rec.getEncoder():device.createCommandEncoder();
     const copies=[h,...blocks].map(src=>{
       const size=n*H*4;workspace+=size;
       const b=device.createBuffer({size,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST|GPUBufferUsage.COPY_SRC});
       e.copyBufferToBuffer(src,0,b,0,size);return b;
     });
     if(!rec)device.queue.submit([e.finish()]);
     map.set(start,{n,copies});
   }};
 }
 const query=async(r,save=false,full=false)=>{
   const tracker=full?null:tap(r,save);
   globalThis.cl01Prefix=tracker;
   try{
     const score=await infer(messages(r));
     return {...score,cached:tracker?.repeat===true};
   }finally{globalThis.cl01Prefix=null}
 };
 const probe=train('time')[0];
 const cold=await query(probe,true);
 assert.deepEqual(cold.scores,fitRecords.find(x=>x.id===probe.id).scores);
 assert.deepEqual((await query(probe)).scores,cold.scores);
 log({type:'cut',cold,workspace});
 const init=tick();
 const rawWeight=await get(weight,0,weight.size);
 const {q,s}=ops.quantize(rawWeight,half);
 rawWeight.fill(0);
 const initial=checksum(q,s);
 const setupMs=tick()-init;
 async function regenerate(){
   const start=tick(),[y,n]=await rows();
   const u=Float64Array.from(unpack(y,'f16'),(v,r)=>v-half(n.readUInt16LE(r*2)));
   y.fill(0);n.fill(0);
   const z=u.map((x,i)=>x/s[i]),high=Math.max(...z.map(Math.abs));
   const row=Int32Array.from(z,v=>Math.round(4096*v/high));
   return {row,u,ms:tick()-start};
 }
 const {row,u,ms}=await regenerate(),again=await regenerate();
 assert.deepEqual(row,again.row);again.row.fill(0);again.u.fill(0);
 log({type:'quantized',setupMs,initial,scales:sha(s),row:sha(row),rowMs:ms,repeatMs:again.ms,
   rowBytes:row.byteLength,amplitudes:new Set(row).size,scaleBytes:s.byteLength});
 const programs={},adapters={},states={};
 for(const t of bands){
   const st=tick(),{d,cols}=factors(train(t).map(baseKey));
   const fitMs=tick()-st;
   for(const arm of ops.modes)for(const sign of [1,-1]){
     const id=t+'/'+arm+'/'+sign;
     const start=tick(),{p,...info}=calibrate(q,s,pin,row,cols,arm,sign);
     const prepare=tick()-start;
     ops.walk(q,p,pin,row);states[id]=checksum(q,s);
     ops.walk(q,p,pin,row,true);assert.equal(checksum(q,s),initial);
     programs[id]=p;
     log({type:'packet',id,t,arm,sign,packet:p.toString('base64'),installed:states[id],fitMs,prepare,...info});
     if(arm==='translation'){
       const size=.08*Math.sqrt(info.energy),raw=peft(d,u,size*sign);
       adapters[t+'/lora/'+sign]=raw;
     }
   }
 }
 for(const a of [1,-1])for(const b of [1,-1]){
   const one='schema/sine/'+a,two='time/sine/'+b;
   for(const id of [one,two])ops.walk(q,programs[id],pin,row);
   states[one+'|'+two]=checksum(q,s);
   for(const id of [two,one])ops.walk(q,programs[id],pin,row,true);
   assert.equal(checksum(q,s),initial);
 }
 log({type:'stackOracle',states:Object.fromEntries(Object.entries(states).filter(([k])=>k.includes('|')))});
 const gpuEdit=await engine(device,w,pin,s,row,get);
 assert(weight.usage&GPUBufferUsage.COPY_DST);
 // Validate the fused projection against a direct dot product on every row.
 const x=Float32Array.from({length:W},(_,i)=>((i*17+9)%101-50)/50);
 const ref=Float64Array.from({length:H},(_,i)=>x.reduce((a,v,j)=>a+v*q[i*W+j],0)*s[i]);
 const inp=device.createBuffer({size:W*4,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.STORAGE});
 const out=device.createBuffer({size:H*4,usage:GPUBufferUsage.COPY_SRC|GPUBufferUsage.STORAGE});
 device.queue.writeBuffer(inp,0,x);
 guard();assert.equal(await digest(),before);
 device.queue.writeBuffer(weight,0,q);q.fill(0);
 globalThis.cl01={weight:w,matmul:gpuEdit.matmul};
 assert.equal(await gpuEdit.digest(),initial);
 gpuEdit.matmul(null,inp,1,out);
 const z=new Float32Array(Uint8Array.from(await get(out,0,H*4)).buffer);
 const diff=Math.max(...z.map((v,i)=>Math.abs(v-ref[i])));
 assert(diff<.0001);inp.destroy();out.destroy();
 const qFull=await query(probe,false,true),qReplay=await query(probe);
 assert.deepEqual(qFull.scores,qReplay.scores);
 assert(gpuEdit.calls()>2);
 log({type:'direct',diff,qFull,qReplay,calls:gpuEdit.calls()});
 const stack=[];
 async function change(id,undo){
   guard();
   const packet=programs[id];assert(packet);
   if(undo)assert.equal(stack.at(-1),id);
   const v=await gpuEdit.change(packet,undo);
   assert.equal(v.error,0);
   if(undo)stack.pop();else stack.push(id);
   const target=stack.join('|');
   assert.equal(v.state,target?states[target]:initial,'state mismatch '+target);
   guard();return {id,undo,...v};
 }
 for(const id of Object.keys(programs)){
   const on=await change(id,false),off=await change(id,true);
   log({type:'roundtrip',id,on,off});
 }
 assert.deepEqual((await query(probe)).scores,qReplay.scores);
 log({type:'verified',count:Object.keys(programs).length,initial});
