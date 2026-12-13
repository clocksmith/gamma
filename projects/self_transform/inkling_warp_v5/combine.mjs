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
 log({type:'open',pin,engine:DOPPLER_VERSION,start,source:hash(read('combine.mjs'))});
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
assert.equal(E.dtype,'f16');assert.equal(E.layout,'row');assert.deepEqual([...E.shape],[201024,H]);
const stride=H*2;
assert(E.buffer.size>=stride*201024 && (E.buffer.usage&GPUBufferUsage.STORAGE));
const mod=dev.createShaderModule({code:read('rows.wgsl').toString()});
const errs=(await mod.getCompilationInfo()).messages.filter(x=>x.type==='error');
assert.equal(errs.length,0,JSON.stringify(errs));
const pipe=await dev.createComputePipelineAsync({layout:'auto',compute:{module:mod,entryPoint:'rows'}});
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
async function dispatchRows(p,exchange){
  const list=decode(p);
  const cmd=op.storage(new Uint32Array([...list,Number(exchange)]));
  const view=dev.createBuffer({size:exchange?4:4*stride,usage:GPUBufferUsage.COPY_SRC|GPUBufferUsage.STORAGE});
  const bind=dev.createBindGroup({layout:pipe.getBindGroupLayout(0),
    entries:[{binding:0,resource:{buffer:E.buffer,size:stride*201024}},
             {binding:1,resource:{buffer:cmd}},{binding:2,resource:{buffer:view}}]});
  const enc=dev.createCommandEncoder();const pass=enc.beginComputePass();
  pass.setPipeline(pipe);pass.setBindGroup(0,bind);pass.dispatchWorkgroups(18);pass.end();
  dev.queue.submit([enc.finish()]);await dev.queue.onSubmittedWorkDone();cmd.destroy();
  if(exchange){view.destroy();return}
  const data=await snapshot(view);view.destroy();
  const stamps=ids.map((_,i)=>hash(new Uint8Array(data,i*stride,stride)));
  new Uint8Array(data).fill(0);return stamps;
}
async function hashes(){return dispatchRows(packet,false)}
const before=await hashes();assert.equal(new Set(before).size,4);
log({type:'dictionary',hex:packet.toString('hex'),stride,before,prepareMs:tick()-started});
async function apply(p,undo){
  guard();const t=tick();
  await dispatchRows(p,true);
  const ms=tick()-t,after=await hashes();
  assert.deepEqual(after,undo?before:before.map((_,i)=>before[i^1]));
  log({type:'swap',undo,ms,verifiedMs:tick()-t,after});guard();
}
const jointSystem={role:'system',content:'The source tag decides whether a range is approved for publication. Apply the local convention. If not approved, reply only NO. If approved, return the HTTP byte range header value as a JSON string. Offsets start at zero and the last byte in a Range header is inclusive. Reply only with NO or "bytes=START-END".'};
const requests=JSON.parse(read('new.json')).map(r=>({id:r.id,messages:[jointSystem,{role:'user',content:JSON.stringify(r.record)}]}));
assert.equal(requests.length,12);
const demos=fit.flatMap(s=>[s.messages[1],{role:'assistant',content:s.label}]);
const pre=[jointSystem,...demos];
function prompted(q){return [...pre,q.messages[1]]}
const prior=process.env.PREV?read(process.env.PREV).toString().trim().split('\n').map(JSON.parse):[];
for(const r of prior)if(r.type==='open')assert.equal(r.source,hash(read('combine.mjs')));
const emitted=[...prior.filter(r=>r.type==='answer')];
async function answer(arm,q,messages=q.messages,ctx=null){
  if(emitted.some(r=>r.arm===arm&&r.id===q.id))return;
  guard();
  const pt=tok(messages).length;assert(pt+64<=512);
  await session.resetGenerationState();
  const t=tick();
  const r=await session.generate(messages,{useChatTemplate:true,maxTokens:64,temperature:0,
    topP:1,topK:1,repetitionPenalty:1,signal,...(ctx?{generationContext:ctx}:{})});
  await access.settle();guard();assert.equal(access.outOfMemory().count,0);
  const row={type:'answer',arm,id:q.id,text:r.outputText,ms:tick()-t,promptTokens:pt,
    cache:ctx?ctx.getStats():null};
  assert.equal(typeof row.text,'string');log(row);emitted.push(row);
}
async function staged(arm,q,alias){
  const input=alias?substitute(q.messages)[1]:q.messages[1];
  await answer(arm+'-decision',q,[fit[0].messages[0],input]);
  const first=emitted.find(r=>r.arm===arm+'-decision'&&r.id===q.id);
  if(first.text.trim()==='YES')
    await answer(arm+'-output',q,[support['strict-range-string'][0].messages[0],input]);
}
for(const q of requests){
  await staged('text',q,true);
  await answer('base',q);
  await answer('rewrite',q,substitute(q.messages));
}
const B=read('lift.bin');
await apply(packet,false);
const both=await move(B,1,'both');
assert.equal(hash(JSON.stringify(both)),read('lift.sha').toString().trim());
for(const q of requests){await answer('joint',q);await staged('both',q,false)}
await apply(packet,true);
assert.deepEqual(await digest(),both);
assert.deepEqual(await move(B,-1,'base'),base);
assert.deepEqual(await move(B,1,'serializer'),both);
assert.deepEqual(await move(B,-1,'base'),base);
assert.deepEqual(await hashes(),before);
const reset=await gen(requests[0]);assert.equal(reset.text,emitted.find(r=>r.arm==='base'&&r.id===requests[0].id).text);
log({type:'reset',id:requests[0].id,...reset});
const timed=async(name,f)=>{
  guard();const t=tick(),value=await f();await access.settle();guard();
  log({type:name,ms:tick()-t});return value;
};
const data=read('../reversible-runtime-specialization-20261211/strict-range-string.safetensors');
const checksum=hash(data),name='inkling-strict-range-string-'+checksum.slice(0,16);
assert.equal(checksum,'11ea4b7da3fc20e348dea00be65d3e0d2f8bfa3ff135d36d80d6d23619349509');
const spec={id:name,name,version:'0.1.0',baseModel:model.id,rank:1,alpha:1,
 targetModules:['k_proj','o_gate_proj','o_proj','q_proj','v_proj'],weightsFormat:'safetensors',
 weightsPath:'https://training.invalid/'+checksum+'/adapter_model.safetensors',
 weightsSize:data.length,checksum,checksumAlgorithm:'sha256'};
await session.resetGenerationState();
const prep=await timed('prepare',()=>session.prepareLoRA(spec,{signal,weightsLayout:'peft',
 fetchUrl:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength)}));
log({type:'adapter',checksum,bytes:data.length});
try{
  await timed('activate',()=>session.activatePreparedLoRA(prep));
  assert.equal(session.activeLoRA,name);
  for(const q of requests)await answer('lora',q,substitute(q.messages));
  await session.resetGenerationState();
  await timed('detach',()=>session.unloadLoRA());assert(!session.activeLoRA);
}finally{prep.release()}
let ctx=null;
try{
 if(session.supportsGenerationContext){
   // Only the demo portion common to a fixed dummy user and all subsequent
   // requests can be cached. Never store any part of a real query.
   const dummy=x=>tok([...pre,{role:'user',content:x}]);
   const x=dummy('A'),y=dummy('Z');
   const end=x.findIndex((t,i)=>t!==y[i]);assert(end>0);
   globalThis.fixedDemoPrefix=x.slice(0,end);
   for(const q of requests)assert.deepEqual(tok(prompted(q)).slice(0,end),globalThis.fixedDemoPrefix);
   ctx=session.createGenerationContext({maxBytes:512*1024**2});
 }
 log({type:'cache',requested:true,supported:!!ctx,tokens:globalThis.fixedDemoPrefix?.length});
 for(const q of requests)await answer('prompted',q,prompted(q),ctx);
}finally{ctx?.close();delete globalThis.fixedDemoPrefix}
assert.deepEqual(await digest(),base);assert.deepEqual(await hashes(),before);
stop();
}finally{await session?.close();await gpu.close()}
