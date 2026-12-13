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
const table=new Uint16Array(65536), f=new Float32Array(1), u=new Uint32Array(f.buffer);
for(let i=0;i<table.length;i++){u[0]=i<<16;table[i]=float32ToFloat16(f[0]);}
const startup=new Map();
async function inspectGPU(w,dev){
 assert(w.buffer.usage & GPUBufferUsage.COPY_SRC);
 const size=w.buffer.size;
 const copy=dev.createBuffer({size,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST});
 const encoder=dev.createCommandEncoder();
 encoder.copyBufferToBuffer(w.buffer,0,copy,0,size);
 dev.queue.submit([encoder.finish()]);
 await copy.mapAsync(GPUMapMode.READ);
 const result=hash(new Uint8Array(copy.getMappedRange()));
 copy.unmap();copy.destroy();
 return result;
}
async function replace(label){
 const actual={},changed=[];
 let c=0;const dig=createHash('sha256');
 for(const [name,{w,dev}] of captures){
  const data=label?read('compiled/'+label+'/'+name):original(name);
  dig.update(data);
  const in16=new Uint16Array(data.buffer,data.byteOffset,data.length/2);
  assert.equal(w.dtype,"f16");
  const arr=new Uint16Array(in16.length);
  for(let i=0;i<in16.length;i++)arr[i]=table[in16[i]];
  assert.equal(arr.byteLength,w.buffer.size);
  assert(w.buffer.usage & GPUBufferUsage.COPY_DST);
  assert.deepEqual(Object.keys(w.materializations),['f16']);
  assert.equal(w.materializations.f16.buffer,w.buffer);
  assert.equal(w.materializations.f16.layout,'row');
  if(!startup.has(name))startup.set(name,await inspectGPU(w,dev));
  dev.queue.writeBuffer(w.buffer,0,arr);
  const got=await inspectGPU(w,dev);
  assert.equal(got,hash(new Uint8Array(arr.buffer,arr.byteOffset,arr.byteLength)));
  if(got!==startup.get(name))changed.push(name);
  actual[name]=got;
  if(++c%4===0)guard();
 }
 log({type:'upload',label,sha:dig.digest('hex'),count:c,actual,changed});
 if(!label)assert.equal(changed.length,0);
}
async function lora(task){
 const data=read('../reversible-runtime-specialization-20261211/'+task+'.safetensors');
 const checksum=hash(data),name='inkling-'+task+'-'+checksum.slice(0,16);
 const spec={id:name,name,version:'0.1.0',baseModel:model.id,rank:1,alpha:1,
 targetModules:['k_proj','o_gate_proj','o_proj','q_proj','v_proj'],weightsFormat:'safetensors',weightsPath:'https://training.invalid/'+checksum+'/adapter_model.safetensors',
 weightsSize:data.length,checksum,checksumAlgorithm:'sha256'};
 const prep=await session.prepareLoRA(spec,{signal,weightsLayout:'peft',fetchUrl:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength)});
 try{await session.activatePreparedLoRA(prep);assert.equal(session.activeLoRA,name)}finally{prep.release()}
}
const prompts=Object.fromEntries(tasks.map(x=>[x,read(x+'/evaluation.jsonl').toString().trim().split('\n').map(JSON.parse)]));
const existing=fs.existsSync(file)?read(file).toString().trim().split('\n').filter(Boolean).map(JSON.parse):[];
const done=(task,arm,p)=>existing.some(x=>x.type==='answer'&&x.id===p.id&&x.task===task&&x.arm===arm);
try{
 const access=await gpu.open({model,mode:'whole-model',manifestBytes:raw});
 await configureDeviceMemoryBudget({maxBytes:24*1024**3});
 log({type:'open',pin,engine:DOPPLER_VERSION,start,source:hash(read('table.mjs'))});
 session=await dr.open({manifest,manifestText:raw.toString(),manifestHash:pin,baseUrl:pathToFileURL(directory+'/').href},{...options,signal});
 assert.equal(captures.size,120);guard();
 assert.equal(session.advanced.getGenerationGeometry().maxSeqLen,512);
 log({type:'loaded',vendor:session.deviceInfo.vendor,dtypes:[...new Set([...captures.values()].map(x=>x.w.dtype))]});
 const gen=async p=>{
  guard();
  await session.resetGenerationState();
  const t=performance.now();
  const r=await session.generate(p.messages,{useChatTemplate:true,maxTokens:64,temperature:0,topP:1,topK:1,repetitionPenalty:1,signal});
  await access.settle();guard();assert.equal(access.outOfMemory().count,0);
  assert.equal(typeof r.outputText,'string');
  return {text:r.outputText,ms:performance.now()-t,promptTokens:session.advanced.tokenizePrompt(p.messages,{useChatTemplate:true}).length};
 };
 const probe=prompts[tasks[0]][0];
 const ref=await gen(probe);log({type:'probe',...ref});
 for(const arm of ['base','lora','plane','spectral','rotation']){
  for(const task of tasks){
   const pending=prompts[task].filter(p=>!done(task,arm,p));
   if(pending.length===0)continue;
   guard();
   await session.resetGenerationState();
   if(arm==='lora')await lora(task);
   if(!['base','lora'].includes(arm))await replace(task+'-'+arm);
   for(const p of pending){
    const row=await gen(p);
    log({type:'answer',task,arm,id:p.id,suite:p.suite,...row});
   }
   if(arm==='lora'){await session.resetGenerationState();await session.unloadLoRA()}
  }
 }
 await replace(null);
 const reset=await gen(probe);assert.equal(reset.text,ref.text);
 log({type:'done',reset,engine:check()});
}finally{await session?.close();await gpu.close()}
