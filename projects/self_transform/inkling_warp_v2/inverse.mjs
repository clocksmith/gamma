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
 log({type:'open',pin,engine:DOPPLER_VERSION,start,source:hash(read('inverse.mjs'))});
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
const {lattice,decode,change}=await import('./lattice.mjs');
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

  const initial=new Uint16Array(await snapshot(w.buffer));
  assert.equal(initial.length,W*H);
  originalHash[l]=stamp(initial);
  state[l]=lattice(decodeFloat16Array(initial), W);
  initial.fill(0);
  conv[l] = bf(
    original("model.layers." + l + ".post_attention_convolution.conv1d.weight"),
  );
  assert.equal(conv[l].length, H * 4);
  keyBuffers[l] = dev.createBuffer({
    size: 512 * W * 4,
    usage: GPUBufferUsage.COPY_SRC | GPUBufferUsage.COPY_DST,
  });
}
let tap = false,
  competitors,
  coverage;
globalThis.keyHook = (rec, l, start, n, width, src) => {
  if (!tap) return;
  assert.equal(width, W);
  assert(layers.includes(l) && start + n <= 512 && start >= 0);
  coverage[l].fill(1, start, start + n);
  const enc = rec ? rec.getEncoder() : dev.createCommandEncoder();
  enc.copyBufferToBuffer(src, 0, keyBuffers[l], start * W * 4, n * W * 4);
  if (!rec) dev.queue.submit([enc.finish()]);
};
globalThis.logitHook = (logits, V, targets) => {
  if (!tap) return;
  competitors = Array.from(targets, (y, j) => {
    let best = y === 0 ? 1 : 0;
    for (let i = 0; i < V; i++)
      if (i !== y && logits[j * V + i] > logits[j * V + best]) best = i;
    return best;
  });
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
// No reads of edited weights from disk. Only the current lattice is persistent.
const packets=Object.values(JSON.parse(read('packets.json'))).map(x=>Buffer.from(x,'hex'));
const view=async l=>stamp(new Uint16Array(await snapshot(destination(l))));
async function write(l){
  const {q,scale}=state[l], buf=new Uint16Array(q.length);
  for(let i=0;i<q.length;i++)buf[i]=float32ToFloat16(q[i]*scale[Math.floor(i/W)]);
  dev.queue.writeBuffer(destination(l),0,buf);
  assert.equal(await view(l),stamp(buf));
  guard();
}
async function hashes(){
  const h=[];
  for(const l of layers)h.push({q:stamp(state[l].q),scale:stamp(state[l].scale),gpu:await view(l)});
  return h;
}
const probes = JSON.parse(read('probe.json'));
async function answers(label,rows){
  const out=[];
  for(const p of rows){
    const r=await gen(p);
    log({type:'probe',label,id:p.id,...r});
    out.push(r.text);
  }
  return out;
}
let scores=0;
async function directions(which, sites){
  const d=Object.fromEntries(sites.map(l=>[l,new Float32Array(H*W)]));
  for(const row of decode(packets[which],pin)){
    const r=await score(row,true);
    scores++;
    assert(row.mid>0 && row.mid<r.tokenCount-1);
    const pos=[0,row.mid,r.tokenCount-1];
    for(const l of sites)keys[l]=new Float32Array(await snapshot(keyBuffers[l]));
    for(const [i,j] of pos.entries()){
      const at=r.promptTokenCount-1+j;
      const a=embedding(r.targetTokenIds[j]),b=embedding(row.contrasts[i]);
      for(const l of sites){
        assert(coverage[l][at]);
        const v=normalized(keys[l].subarray(at*W,(at+1)*W));
        const u=normalized(a.map((x,k)=>((x-b[k])*gamma[k]*(1+conv[l][k*4+3]))/Math.sqrt(5)));
        const z=d[l];
        for(let k=0;k<H;k++)for(let j=0;j<W;j++)z[k*W+j]+=u[k]*v[j];
      }
    }
    for(const l of sites)keys[l]=null;
  }
  return d;
}
const before=await answers('native',probes);
for(const l of layers)await write(l);
const base=await hashes();
const qout=await answers('lattice',probes);
log({type:'lattice',original:layers.map(l=>originalHash[l]),base,
  equal:before.map((s,i)=>s===qout[i]),weights:2*H*W*2,scales:2*H*4,
  gpuKeyBytes:2*512*W*4,packetBytes:packets.map(p=>p.length),memory:process.memoryUsage()});
const seen={};
async function transition(ids,sign){
  const startTime=performance.now(),initialScores=scores;
  const order=sign>0?[23,22]:[22,23];
  // Replay fresh for each layer, even when a single pass could provide both.
  // The current projection never affects its own key.
  for(const l of order){
    for(const id of ids){
      const z=(await directions(id,[l]))[l];
      const factor=grid[packets[id][4]]/(Math.SQRT2*norm(z));
      const changed=change(state[l],z,factor,sign);
      await write(l);
      log({type:'step',ids,id,l,sign,direction:stamp(z),factor,...changed,hashes:await hashes()});
    }
  }
  const now=await hashes();
  const key=ids.slice().sort().join('');
  if(sign<0)assert.deepEqual(now,base);
  else if(seen[key])assert.deepEqual(now,seen[key]);
  else seen[key]=now;
  log({type:'transition',ids,sign,now,ms:performance.now()-startTime,passes:scores-initialScores,
       peakRSSKiB:process.resourceUsage().maxRSS});
}
for(const id of [0,1]){
  await transition([id],1);
  await answers('active'+id,probes.slice(2*id,2*id+2));
  await transition([id],-1);
}
await transition([0,1],1);
await transition([0,1],-1);
await transition([1],1); // remove A by clearing both then replaying B
await transition([1],-1);
assert.deepEqual(await answers('reset',probes),qout);
log({type:'verified',scores,base,peakRSSKiB:process.resourceUsage().maxRSS});
for(const l of layers)keyBuffers[l].destroy();
guard();log({type:'done',engine:check()});
}finally{await session?.close();await gpu.close()}
