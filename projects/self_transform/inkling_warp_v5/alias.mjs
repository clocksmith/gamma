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
 log({type:'open',pin,engine:DOPPLER_VERSION,start,source:hash(read('alias.mjs'))});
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
const { deflateRawSync, inflateRawSync } = await import("node:zlib");
const dev = [...captures.values()][0].dev;
const layers = [22, 23],
  W = 3072,
  H = 2304;
const grid = [0, 0.25, -0.25, 1, -1, 4, -4];
const site = (l) => "model.layers." + l + ".self_attn.o_proj.linear.weight";
const norm = (x) => Math.sqrt(x.reduce((a, b) => a + b * b, 0));
const stamp = (a) => hash(new Uint8Array(a.buffer, a.byteOffset, a.byteLength));
const normalized = (x) => {
  const n = norm(x);
  assert(n > 0 && Number.isFinite(n));
  return x.map((v) => v / n);
};
const destination = (l) => captures.get(site(l)).w.buffer;
async function snapshot(buf) {
  assert(buf.usage & GPUBufferUsage.COPY_SRC);
  const copy = dev.createBuffer({
    size: buf.size,
    usage: GPUBufferUsage.MAP_READ | GPUBufferUsage.COPY_DST,
  });
  const e = dev.createCommandEncoder();
  e.copyBufferToBuffer(buf, 0, copy, 0, buf.size);
  dev.queue.submit([e.finish()]);
  await copy.mapAsync(GPUMapMode.READ);
  const b = copy.getMappedRange().slice(0);
  copy.unmap();
  copy.destroy();
  return b;
}
function bf(data) {
  const out = new Float32Array(data.length / 2),
    bits = new Uint32Array(out.buffer);
  for (let i = 0; i < bits.length; i++)
    bits[i] = data.readUInt16LE(2 * i) << 16;
  return out;
}
const keyBuffers=[], conv=[], keys=[], state=[];
const {decodeFloat16Array}=await import('./node_modules/dopplerx/src/formats/float16.js');
const {lattice}=await import('./lattice.mjs');
const {unpack}=await import('./compact.mjs');
const op=await (await import('./gpu.mjs')).kernel(dev);
async function init(buf) {
  const initial=new Uint16Array(await snapshot(buf));
  const {q,scale}=lattice(decodeFloat16Array(initial), W);
  const st={codes:op.storage(q),scales:op.storage(scale),view:buf};
  initial.fill(0);q.fill(0);scale.fill(0);
  return st;
}
const originalHash=[];
const gamma = bf(original("model.norm.weight"));
const hname = "lm_head.weight",
  head = manifest.tensors[hname];
assert.deepEqual(head.shape, [200058, H]);
const embedding = (id) => {
  let offset = id * H * 2;
  const b = Buffer.alloc(H * 2);
  let got = 0;
  for (const chunk of head.spans) {
    if (offset >= chunk.size) {
      offset -= chunk.size;
      continue;
    }
    const len = Math.min(chunk.size - offset, b.length - got);
    const fd = fs.openSync(
      directory +
        "/" +
        manifest.shards[chunk.shardIndex ?? chunk.shard].filename,
      "r",
    );
    assert.equal(fs.readSync(fd, b, got, len, chunk.offset + offset), len);
    fs.closeSync(fd);
    got += len;
    offset = 0;
    if (got === b.length) break;
  }
  assert.equal(got, b.length);
  return bf(b);
};
for (const l of layers) {
  const w = captures.get(site(l)).w;
  assert.equal(w.dtype, "f16");
  assert.deepEqual(Object.keys(w.materializations), ["f16"]);
  assert.equal(w.materializations.f16.buffer, w.buffer);

  originalHash[l]=hash(new Uint8Array(await snapshot(w.buffer)));
  state[l]=await init(w.buffer);
  conv[l] = bf(
    original("model.layers." + l + ".post_attention_convolution.conv1d.weight"),
  );
  assert.equal(conv[l].length, H * 4);
  keyBuffers[l] = dev.createBuffer({
    size: 3 * W * 4,
    usage: GPUBufferUsage.COPY_SRC | GPUBufferUsage.COPY_DST,
  });
}
let wanted=[], tap = false,
  competitors,
  coverage;
globalThis.keyHook = (rec, l, start, n, width, src) => {
  if (!tap) return;
  assert.equal(width, W);
  assert(layers.includes(l) && start + n <= 512 && start >= 0);
  coverage[l].fill(1, start, start + n);
  const enc = rec ? rec.getEncoder() : dev.createCommandEncoder();
  for(const [i,at] of wanted.entries()){
    if(at>=start && at<start+n)enc.copyBufferToBuffer(src,(at-start)*W*4,keyBuffers[l],i*W*4,W*4);
  }
  if (!rec) dev.queue.submit([enc.finish()]);
};
async function score(row, capture) {
  guard();
  await session.resetGenerationState();
  tap = capture;
  coverage = { 22: new Uint8Array(512), 23: new Uint8Array(512) };
  competitors = null;
  const r = await session.scoreTargetSequence(
    { messages: row.messages, target: row.target, maxSeqLen: 512 },
    { signal },
  );
  tap = false;
  await access.settle();
  guard();
  assert.equal(access.outOfMemory().count, 0);
  assert(Number.isFinite(r.meanLogProb) && r.meanLogProb <= 0);
  return r;
}
const tick=()=>performance.now();
const support=JSON.parse(read('supports.json'));


const leakage=JSON.parse(read('diagnostic.json')).leak;
const preflight=async (l,t,g,s)=>op.dispatch(state[l],t,g,s,false);
const write=async (l,t,g,s)=>op.dispatch(state[l],t,g,s,true);
const sha=async b=>hash(new Uint8Array(await snapshot(b)));
async function digest(){
  const d=[];
  for(const l of layers){
    const {codes,scales,view}=state[l];
    d.push({q:await sha(codes),scale:await sha(scales),gpu:await sha(view)});
  }
  guard();return d;
}
const bytes=1*(H+W)*4;
const zero=op.storage(new Float32Array(bytes/4));
for(const l of layers)await write(l,zero,0,0);
zero.destroy();
const base=await digest();
const config=manifest.inference;
log({type:'setup',original:layers.map(l=>originalHash[l]),base,sites:layers,
  profile: model.loadOptions.runtimeConfig.inference.kvcache.maxSeqLen,
  sessionCap:inference.kvcache.maxSeqLen,slidingWindow:config.attention.slidingWindow,
  layerTypes:config.layerPattern.layerTypes,schedule:config.executionSchedule,
  codeBytes:layers.reduce((n,l)=>n+state[l].codes.size,0),
  scaleBytes:layers.reduce((n,l)=>n+state[l].scales.size,0),
  keyBytes:layers.reduce((n,l)=>n+keyBuffers[l].size,0),factorBytes:2*bytes});
async function move(packet,sign,label){
  guard();
  const start=tick(),{keys,gain,a,b,kind}=unpack(packet,pin);
  const aa=embedding(a),bb=embedding(b);
  const order=sign>0?[23,22]:[22,23];
  const c={};
  for(const l of order){
    const buf=new Float32Array(H+W);
    buf.set(normalized(aa.map((x,k)=>((x-bb[k])*gamma[k]*(1+conv[l][k*4+3]))/Math.sqrt(5))));
    buf.set(keys[l-22],H);c[l]=op.storage(buf);
  }
  for(const commit of [false,true])for(const l of order)
    await op.dispatch(state[l],c[l],gain,sign,commit,kind);
  for(const l of order)c[l].destroy();
  guard();
  const ms=tick()-start,hashes=await digest();
  log({type:'move',kind,label,sign,order,ms,verifiedMs:tick()-start,hashes});
  return hashes;
}
const stop=()=>{
  for(const l of layers){state[l].codes.destroy();state[l].scales.destroy();keyBuffers[l].destroy()}
  op.close();guard();log({type:'done',end:check(),peakKiB:process.resourceUsage().maxRSS});
};
const {fit,dev:queries}=JSON.parse(read('inputs.json'));
const started=tick();
const E=globalThis.inputWeights;
log({type:'embeddings',kind:E?.kind,dtype:E?.dtype,layout:E?.layout,shape:E?.shape,
  size:E?.buffer?.size??E?.size,sections:E?.sections?.map(x=>[x.rowStart,x.rowCount,x.buffer.size])});
assert(E&&(!E.layout||E.layout==='row'));
const sections=E.sections??[{buffer:E.buffer??E,rowStart:0,rowCount:201024}];
const stride=sections[0].buffer.size/sections[0].rowCount;
assert([H*2,H*4].includes(stride));
const tokens=new Map([['birch',45210],['cedar',45504],['approved',86675],['denied',109065]]);
const tag=m=>JSON.parse(m[1].content).source;
const mapping=new Map();
for(const {messages,label} of fit){
  const word=label==='YES'?'approved':'denied';
  const k=tag(messages);assert(!mapping.has(k)||mapping.get(k)===word);
  mapping.set(k,word);
}
function substitute(m){
  const r=JSON.parse(m[1].content);r.source=mapping.get(r.source);
  return [m[0],{role:'user',content:JSON.stringify(r)}];
}
const tok=m=>Array.from(session.advanced.tokenizePrompt(m,{useChatTemplate:true}));
const body=Buffer.alloc(36);
body.write('SW05');Buffer.from(pin,'hex').copy(body,4,0,16);
[...mapping].flat().forEach((t,i)=>body.writeUInt32LE(tokens.get(t),20+4*i));
const packet=Buffer.concat([body,Buffer.from(hash(body).slice(0,32),'hex')]);
function decode(p){
  assert(p.length===52&&p.subarray(0,4).toString()==='SW05'&&p.subarray(4,20).toString('hex')===pin.slice(0,32));
  assert.equal(hash(p.subarray(0,36)).slice(0,32),p.subarray(36).toString('hex'));
  const ids=[0,1,2,3].map(i=>p.readUInt32LE(20+4*i));
  assert(new Set(ids).size===4&&ids.every(x=>x<200058));return ids;
}
const ids=decode(packet);
for(const q of [...fit,...queries]){
  const t=tok(q.messages),u=tok(substitute(q.messages));
  assert.equal(t.filter(v=>ids.includes(v)).length,1);
  assert.deepEqual(t.map(v=>ids.includes(v)?ids[ids.indexOf(v)^1]:v),u);
}
function locate(id){
  const s=sections.find(s=>id>=s.rowStart&&id<s.rowStart+s.rowCount);assert(s);
  assert(s.buffer.size===s.rowCount*stride);
  assert((s.buffer.usage&GPUBufferUsage.COPY_SRC)&&(s.buffer.usage&GPUBufferUsage.COPY_DST));
  return [s.buffer,(id-s.rowStart)*stride];
}
async function hashes(){
  const tmp=dev.createBuffer({size:4*stride,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
  const enc=dev.createCommandEncoder();
  ids.forEach((id,i)=>enc.copyBufferToBuffer(...locate(id),tmp,i*stride,stride));
  dev.queue.submit([enc.finish()]);await tmp.mapAsync(GPUMapMode.READ);
  const data=tmp.getMappedRange();
  const a=ids.map((_,i)=>hash(new Uint8Array(data,i*stride,stride)));
  tmp.unmap();tmp.destroy();return a;
}
const before=await hashes();assert.equal(new Set(before).size,4);
log({type:'dictionary',hex:packet.toString('hex'),stride,before,prepareMs:tick()-started});
async function apply(p,undo){
  guard();const t=tick(),list=decode(p);
  const tmp=dev.createBuffer({size:2*stride,usage:GPUBufferUsage.COPY_SRC|GPUBufferUsage.COPY_DST});
  const enc=dev.createCommandEncoder();
  for(const j of (undo?[2,0]:[0,2])){
    const a=locate(list[j]),b=locate(list[j+1]);
    enc.copyBufferToBuffer(...a,tmp,0,stride);enc.copyBufferToBuffer(...b,tmp,stride,stride);
    enc.copyBufferToBuffer(tmp,0,...b,stride);enc.copyBufferToBuffer(tmp,stride,...a,stride);
  }
  dev.queue.submit([enc.finish()]);await dev.queue.onSubmittedWorkDone();tmp.destroy();
  const ms=tick()-t,after=await hashes();
  assert.deepEqual(after,undo?before:before.map((_,i)=>before[i^1]));
  log({type:'swap',undo,ms,verifiedMs:tick()-t,after});guard();
}
const controls=read('prompts.jsonl').toString().trim().split('\n').map(JSON.parse).filter(x=>x.task==='retention');
assert.equal(controls.length,8);
const collisions=queries.slice(0,2).map(r=>({id:'reverse-'+r.id,messages:substitute(r.messages)}));
async function emit(arm,q){
  const answer=await gen(q);log({type:'answer',arm,id:q.id,...answer});
}
for(const q of queries)await emit('rewrite',{...q,messages:substitute(q.messages)});
for(const q of controls)await emit('control',q);
await apply(packet,false);
for(const q of queries)await emit('swap',q);
for(const q of collisions)await emit('reverse',q);
for(const q of controls)await emit('retained',q);
await apply(packet,true);
assert.deepEqual(await digest(),base);
await emit('reset',queries[0]);
stop();
}finally{await session?.close();await gpu.close()}
