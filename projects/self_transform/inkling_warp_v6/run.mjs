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
 log({type:'open',pin,engine:DOPPLER_VERSION,start,source:hash(read('run.mjs'))});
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
 if(mode!=='smoke'){
   assert.equal(setup.ht,'f32');
   const ex=JSON.parse(read('examples.json')),support=JSON.parse(read('support.json'));
   const plans=mode==='check'?JSON.parse(read('plans.json')):null;
   const instruction={
     refund:'Is the customer asking for money back now, not just mentioning a refund or asking for a different remedy?',
     delivery:'Is the customer asking now for delivery status, location or arrival time?'
   };
   function prompt(r,few){
     const demo=few?ex.filter(a=>a.block===r.block&&a.pair<3)
       .map(a=>a.text+' => '+support[a.id]+'\n').join(''):'';
     return [{role:'system',content:instruction[r.policy]+' Answer YES or NO.'},
       {role:'user',content:demo+r.text+' =>'}];
   }
   log({type:'data',mode,examples:hash(read('examples.json')),support:hash(read('support.json')),
        plans:plans?hash(read('plans.json')):null});
   if(mode==='base'){
     const [a,b]=await rows();
     const diff=Float32Array.from(unpack(a,'f16'),(v,i)=>v-half(b.readUInt16LE(i*2)));
     a.fill(0);b.fill(0);
     log({type:'feature',difference:Buffer.from(diff.buffer).toString('base64')});diff.fill(0);
   }
   let i=0;
   for(const r of ex){
     if(mode!=='base'&&r.pair<3)continue;
     if(mode!=='check'){
       if(i++ < Number(process.env.SKIP||0))continue;
       const result=await infer(prompt(r,mode==='prompt'));
       log({type:mode,id:r.id,...result,...(mode==='base'?{vector:hidden.toString('base64')}:{})});
     }else{
       if(r!==ex.find(a=>a.block===r.block&&a.pair===3))continue;
       for(const arm of (r.block%2?['fixed','evolving']:['evolving','fixed'])){
         if(i++ < Number(process.env.SKIP||0))continue;
         const packet=Buffer.from(plans[r.block][arm],'base64');
         const install=await swap(packet);
         const results=[];
         for(const a of ex.filter(a=>a.block===r.block&&a.pair>2)){
           results.push({id:a.id,...await infer(prompt(a,false))});
         }
         const revert=await swap(packet);
         assert.deepEqual(revert.sha,root);
         log({type:'check',block:r.block,arm,install,results,revert});
       }
     }
   }
   assert.deepEqual(await stamps(),root);
   const replay=await infer(sample);assert.deepEqual(replay.scores,warm.scores);log({type:'replay',replay});
 }
 log({type:'done',end:check()});
}finally{await session?.close();await gpu.close()}
