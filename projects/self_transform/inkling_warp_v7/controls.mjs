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
 const w=captures.get('model.layers.23.self_attn.o_proj.linear.weight').w;
 const W=3072,H=2304,weight=w.buffer;
 assert(w.dtype==='f16'&&w.layout==='row'&&weight.size===2*W*H&&w.materializations.f16.buffer===weight);
 assert(weight.usage&GPUBufferUsage.STORAGE);
 assert.deepEqual(manifest.tensors['model.layers.23.self_attn.o_proj.linear.weight'].shape,[H,W]);
 const digest=async()=>{const b=await get(weight,0,weight.size);const h=hash(b);b.fill(0);return h};
 const before=await digest();
 assert.equal(before,'51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8');
 log({type:'projection',size:weight.size,before,layout:w.layout,shape:[H,W],dtype:w.dtype});
 const cases=JSON.parse(read('deadline.json'));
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
 if(mode==='prompt'){
  const {choose,calibrate}=await import('./select.mjs');
  const {kernel}=await import('./gpu.mjs');
  const {randomPairs,activation,peft,retrieve}=await import('./alternatives.mjs');
  const [y,n]=await rows();
  const dir=Int32Array.from(unpack(y,'f16'),(x,i)=>x>=half(n.readUInt16LE(i*2))?1:-1);
  y.fill(0);n.fill(0);
  const run=await kernel(device,weight,dir,get,pin);
  const fit=JSON.parse(read('fit.json')).map(r=>({key:new Float32Array(Uint8Array.from(Buffer.from(r.key,'base64')).buffer),y:r.y}));
  const pairs=choose(fit);
  const reference=calibrate(pin,await get(weight,0,weight.size),half,dir,pairs,1,1);
  const norm=Math.sqrt(reference.energy)*.5;
  const keyHook=globalThis.keyHook;
  const order=['rank','nonlinear-act','linear-act','random','retrieve'];
  for(const [i,arm] of order.entries())for(const sign of arm==='retrieve'?[1]:[1,-1]){
    const idx=i*2+(sign<0?1:0);
    if(idx<Number(process.env.SKIP||0))continue;
    guard();
    let adapter=null,handler=null,patch=null;
    const t=performance.now();
    const details={};
    await session.resetGenerationState();
    if(arm==='rank'){
      const data=peft(fit,dir,norm*sign);
      const checksum=hash(data),name='iw7-dev-'+checksum.slice(0,16);
      const spec={id:name,name,version:'0.1.0',baseModel:model.id,rank:1,alpha:1,
       targetModules:['o_proj'],weightsFormat:'safetensors',
       weightsPath:'https://training.invalid/'+checksum+'/adapter_model.safetensors',
       weightsSize:data.length,checksum,checksumAlgorithm:'sha256'};
      adapter=await session.prepareLoRA(spec,{signal,weightsLayout:'peft',
       fetchUrl:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength)});
      const s=performance.now();
      await session.activatePreparedLoRA(adapter);assert.equal(session.activeLoRA,name);
      Object.assign(details,{norm,checksum,bytes:data.length,toggle:performance.now()-s});
    }else if(arm.endsWith('-act')){
      handler=await activation(device,pairs,fit,Number(arm==='nonlinear-act'),sign);
      globalThis.keyHook=handler.hook;
      Object.assign(details,{scale:handler.scale,rms:handler.rms,relative:handler.relative,bytes:handler.bytes});
    }else if(arm==='random'){
      const {p,expected,...meta}=calibrate(pin,await get(weight,0,weight.size),half,dir,randomPairs(),1,sign);
      patch=p;
      const dispatch=await run(p,false);assert.equal(await digest(),expected);
      Object.assign(details,{expected,packet:p.toString('base64'),dispatch,...meta});
    }
    log({type:'on',idx,arm,sign,details,prepMs:performance.now()-t});
    let total=0;
    for(const r of cases){
      if(arm==='retrieve'&&r.part==='fit')continue;
      const result=await infer(messages(arm==='retrieve'?{...r,text:retrieve(r,cases.slice(0,8))}:r));
      total+=result.tokens;
      log({type:'obs',idx,arm,sign,id:r.id,...result});
    }
    if(handler)assert.equal(handler.tokens(),total);
    await session.resetGenerationState();
    const off=performance.now();
    if(patch)await run(patch,true);
    if(handler){globalThis.keyHook=keyHook;handler.close()}
    if(adapter){await session.unloadLoRA();assert(!session.activeLoRA);adapter.release()}
    const detach=performance.now()-off;
    const state=await digest();assert.equal(state,before);
    const verified=performance.now()-off;
    const replay=await infer(sample);assert.deepEqual(replay.scores,warm.scores);
    log({type:'off',idx,arm,sign,detach,verified,state,replay,total});
  }
 }
 log({type:'done',end:check()});
}finally{await session?.close();await gpu.close()}
