import assert from "node:assert/strict";
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {createNativeGpuHost} from './server/native-gpu-host.js';
import {dr,DOPPLER_VERSION} from 'dopplerx/compat';
import {configureDeviceMemoryBudget} from 'dopplerx/partitions';
import {installNodeFileFetchShim} from './node_modules/dopplerx/src/tooling/node-file-fetch.js';
import {float32ToFloat16} from './node_modules/dopplerx/src/formats/float16.js';

const read=x=>fs.readFileSync(x), hash=x=>createHash('sha256').update(x).digest('hex');
const directory=process.env.MODEL, raw=read(directory+'/manifest.json'),manifest=JSON.parse(raw);
const pin=hash(raw),tasks=['strict-range-string','tensor-byte-range'];
assert.equal(pin,'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17');
assert.equal(DOPPLER_VERSION,'0.2.10');
const captures=new Map();
globalThis.captureWeight=(name,w,dev)=>{
 if(!/^model\.layers\.\d+\.self_attn\.(?:[qkvo]_proj\.linear|o_proj\.gate_proj)\.weight$/.test(name))return;
 assert(!captures.has(name)&&w.layout==='row');
 captures.set(name,{w,dev});
};
function original(name){
 const d=manifest.tensors[name];
 return Buffer.concat((d.spans??[d]).map(p=>{
  const fd=fs.openSync(directory+'/'+manifest.shards[p.shardIndex??p.shard].filename,'r');
  const b=Buffer.alloc(p.size);assert.equal(fs.readSync(fd,b,0,p.size,p.offset),p.size);fs.closeSync(fd);return b;
 }));
}
const file=process.argv[2];
const log=row=>fs.appendFileSync(file,JSON.stringify({...row,at:Date.now()})+'\n');
const check=()=>{
 const dir='/proc/'+process.env.WATCH_GPU_PID+'/fdinfo';
 let ticks=0n;const clients=new Set();
 for(const fd of fs.readdirSync(dir)){
  let s;try{s=read(dir+'/'+fd).toString()}catch(e){if(e.code==='ENOENT')continue;throw e}
  const id=s.match(/^drm-client-id:\s*(\d+)/m)?.[1],tick=s.match(/^drm-engine-gfx:\s*(\d+)/m)?.[1];
  if(id&&tick&&!clients.has(id)){clients.add(id);ticks+=BigInt(tick)}
 }
 assert(clients.size>0);
 return String(ticks)
};
const start=check();
const guard=()=>assert.equal(check(),start,'live Reploid provider became active');
const model=JSON.parse(read('chat-models.json')).find(x=>x.id===manifest.modelId);
const options=structuredClone(model.loadOptions);
const {inference}=options.runtimeConfig;
inference.kvcache.maxSeqLen=512;
Object.assign(inference.session,{prefillTokenChunkSize:32,prefillMaxInFlightChunks:1,prefillChunkSubmitMode:'sync'});
inference.session.kvcache.maxSeqLen=512;
globalThis.fetch=async()=>{throw Error('No external fetch')};
installNodeFileFetchShim();
const gpu=createNativeGpuHost(()=>import('webgpu'));
const signal=AbortSignal.timeout(48*60*1000);
let session;
try{
 const access=await gpu.open({model,mode:'whole-model',manifestBytes:raw});
 await configureDeviceMemoryBudget({maxBytes:24*1024**3});
 log({type:'open',pin,engine:DOPPLER_VERSION,start,source:hash(read('fused.mjs'))});
 session=await dr.open({manifest,manifestText:raw.toString(),manifestHash:pin,baseUrl:pathToFileURL(directory+'/').href},{...options,signal});
 assert.equal(captures.size,120);guard();
 assert.equal(session.advanced.getGenerationGeometry().maxSeqLen,512);
 log({type:'loaded',vendor:session.deviceInfo.vendor,dtypes:[...new Set([...captures.values()].map(x=>x.w.dtype))]});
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
 const w=captures.get('model.layers.23.self_attn.o_proj.linear.weight').w;
 const W=3072,H=2304,weight=w.buffer;
 assert(w.dtype==='f16'&&w.layout==='row'&&weight.size===2*W*H&&w.materializations.f16.buffer===weight);
 assert(weight.usage&GPUBufferUsage.STORAGE);
 assert.deepEqual(manifest.tensors['model.layers.23.self_attn.o_proj.linear.weight'].shape,[H,W]);
 const digest=async()=>{const b=await get(weight,0,weight.size);const h=hash(b);b.fill(0);return h};
 const before=await digest();
 assert.equal(before,'51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8');
 log({type:'projection',size:weight.size,before,layout:w.layout,shape:[H,W],dtype:w.dtype});
 const cases=JSON.parse(read('cases.json'));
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
 const prior=read('origin.jsonl');
 const previous=prior.toString().trim().split('\n').map(JSON.parse);
 assert.equal(previous.at(-1).type,'done');
 const steps8=previous.filter(r=>r.type==='switch');
 assert.equal(steps8.length,100);
 const choice=bands.map(t=>previous.find(v=>v.type==='selection'&&v.arm==='sine'&&v.t===t).winner);
 for(const id of choice){
   assert.equal(previous.find(v=>v.type==='packet'&&v.id===id).packet,programs[id].toString('base64'));
 }
 const {engine:batch}=await import('./bundled.mjs');
 const bundle=await batch(device,w,pin,s,row,get);
 log({type:'trace',sha:sha(prior),choice});
 let now=[];
 for(const event of steps8){
   guard();
   const start=tick();
   const edits=[...now.slice().reverse().map(id=>({p:programs[id],undo:true})),
     ...event.goal.map(id=>({p:programs[id],undo:false}))];
   const result=await bundle.change(edits);
   const target=event.goal.length?states[event.goal.join('|')]:initial;
   assert.equal(result.error,0);assert.equal(result.state,target);
   assert.equal(result.state,event.events.at(-1).state);
   now=event.goal;
   guard();const elapsed=tick()-start;
   log({type:'fused',idx:event.idx,goal:now,...result,elapsed});
 }
 assert(!now.length);
 const finalProbe=await query(probe,false,true);assert.deepEqual(finalProbe.scores,qFull.scores);
 log({type:'fusedComplete',finalProbe,state:await bundle.digest()});
 log({type:'done',end:check()});
}finally{await session?.close();await gpu.close()}
