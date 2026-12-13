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
inference.kvcache.maxSeqLen=768;
Object.assign(inference.session,{prefillTokenChunkSize:32,prefillMaxInFlightChunks:1,prefillChunkSubmitMode:'sync'});
inference.session.kvcache.maxSeqLen=768;
globalThis.fetch=async()=>{throw Error('No external fetch')};
installNodeFileFetchShim();
const gpu=createNativeGpuHost(()=>import('webgpu'));
const signal=AbortSignal.timeout(48*60*1000);
let session;
async function lora(task){
 const data=read('../reversible-runtime-specialization-20261211/'+task+'.safetensors');
 const checksum=hash(data),name='inkling-'+task+'-'+checksum.slice(0,16);
 const spec={id:name,name,version:'0.1.0',baseModel:model.id,rank:1,alpha:1,
 targetModules:['k_proj','o_gate_proj','o_proj','q_proj','v_proj'],weightsFormat:'safetensors',weightsPath:'https://training.invalid/'+checksum+'/adapter_model.safetensors',
 weightsSize:data.length,checksum,checksumAlgorithm:'sha256'};
 const prep=await session.prepareLoRA(spec,{signal,weightsLayout:'peft',fetchUrl:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength)});
 try{await session.activatePreparedLoRA(prep);assert.equal(session.activeLoRA,name)}finally{prep.release()}
}

try{
 const access=await gpu.open({model,mode:'whole-model',manifestBytes:raw});
 await configureDeviceMemoryBudget({maxBytes:24*1024**3});
 log({type:'open',pin,engine:DOPPLER_VERSION,start,source:hash(read('protect.mjs'))});
 session=await dr.open({manifest,manifestText:raw.toString(),manifestHash:pin,baseUrl:pathToFileURL(directory+'/').href},{...options,signal});
 assert.equal(captures.size,120);guard();
 assert.equal(session.advanced.getGenerationGeometry().maxSeqLen,768);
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
const orig = [],
  fp = [],
  conv = [],
  keyBuffers = [],
  keys = [];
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
  orig[l] = new Uint16Array(await snapshot(w.buffer));
  assert.equal(orig[l].length, W * H);
  fp[l] = bf(original(site(l)));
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
  if(retentionProbe){
    const row=2*V;
    assert.deepEqual(Array.from(targets),[68383,198,1]);
    margin={quote:logits[row+1],end:logits[row+200010],diff:logits[row+1]-logits[row+200010]};
  }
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
function pack(rows, index) {
  const h = Buffer.alloc(24);
  h.write("IT01");
  h[4] = index;
  h[5] = 22;
  h[6] = 23;
  h[7] = 4;
  Buffer.from(pin, "hex").copy(h, 8, 0, 16);
  const demo = [
    rows[0].messages[0].content,
    rows.map((r) => [r.messages[1].content, r.target]),
  ];
  const b = Buffer.concat([
    h,
    deflateRawSync(JSON.stringify(demo), { level: 9 }),
  ]);
  return Buffer.concat([b, Buffer.from(hash(b), "hex").subarray(0, 16)]);
}
function unpack(p) {
  assert(
    p.length <= 512 &&
      hash(p.subarray(0, -16)).startsWith(p.subarray(-16).toString("hex")),
  );
  const [system, demo] = JSON.parse(inflateRawSync(p.subarray(24, -16)));
  const rows = demo.map(([user, target]) => ({
    messages: [
      { role: "system", content: system },
      { role: "user", content: user },
    ],
    target,
  }));
  assert.deepEqual(pack(rows, p[4]), p);
  return rows;
}
async function fit(rows,keep=true) {
  const d = { 22: new Float32Array(W * H), 23: new Float32Array(W * H) },
    losses = [],
    positions = [];
  for (const row of rows) {
    const r = await score(row, true);
    losses.push(-r.meanLogProb);
    assert(r.tokenCount >= 3 && competitors.length === r.tokenCount);
    const mid = r.tokenLogProbs
      .slice(1, -1)
      .reduce((i, p, j) => (p < r.tokenLogProbs[i] ? j + 1 : i), 1);
    const pos = [0, mid, r.tokenCount - 1];
    positions.push(pos.map((j) => [j, r.targetTokenIds[j], competitors[j]]));
    for (const l of layers)
      keys[l] = new Float32Array(await snapshot(keyBuffers[l]));
    for (const j of pos) { if(!keep && j===pos[2])continue;
      const at = r.promptTokenCount - 1 + j;
      const a = embedding(r.targetTokenIds[j]),
        b = embedding(competitors[j]);
      for (const l of layers) {
        assert(coverage[l][at]);
        const v = key(keys[l].subarray(at * W, (at + 1) * W),l);
        const u = normalized(
          a.map(
            (x, i) =>
              ((x - b[i]) * gamma[i] * (1 + conv[l][i * 4 + 3])) / Math.sqrt(5),
          ),
        );
        const z = d[l];
        for (let i = 0; i < H; i++) {
          const t = u[i];
          for (let j = 0; j < W; j++) z[i * W + j] += t * v[j];
        }
      }
    }
  }
  const factors = layers.map((l) => 1 / (norm(d[l]) * Math.SQRT2));
  assert(factors.every(Number.isFinite));
  return { d, factors, positions, losses };
}
async function install(fit, s) {
  guard();
  const hashes = [];
  for (const [i, l] of layers.entries()) {
    let a = orig[l];
    if (s !== 0) {
      const z = fit.d[l],
        m = fp[l],
        c = fit.factors[i] * s;
      a = new Uint16Array(m.length);
      let changes = 0;
      for (let j = 0; j < a.length; j++) {
        a[j] = float32ToFloat16(m[j] + z[j] * c);
        if (a[j] !== orig[l][j]) changes++;
      }
      assert(changes > 0);
    }
    dev.queue.writeBuffer(destination(l), 0, a);
    const verify = stamp(new Uint16Array(await snapshot(destination(l))));
    assert.equal(verify, stamp(a));
    hashes.push(verify);
  }
  guard();
  return hashes;
}
const baseline = await install(null, 0);
log({
  type: "sites",
  layers,
  baseline,
  snapshotBytes: layers.reduce((a, l) => a + orig[l].byteLength, 0),
  keyBytes: 2 * 512 * W * 4,
});

const {records,leak}=JSON.parse(read('diagnostic.json'));
const task=tasks[0], choice=JSON.parse(read('fresh/choices.json'))[task];
const packet=Buffer.from(choice.packet,'hex'), demos=unpack(packet);
let retentionProbe=false,margin=null,project=false;
const basis={22:[],23:[]}, samples={22:0,23:0};
function orthogonal(x,l){
  const a=Float64Array.from(x);
  for(let pass=0;pass<2;pass++)for(const q of basis[l]){
    let t=0;
    for(let j=0;j<W;j++)t+=a[j]*q[j];
    for(let j=0;j<W;j++)a[j]-=t*q[j];
  }
  return a;
}
function key(x,l){
  if(!project)return normalized(x);
  const a=orthogonal(x,l);
  assert(norm(a)>1e-6*norm(x));
  return Float32Array.from(normalized(a));
}
const refs=JSON.parse(read('references.json'));
for(const [sys,user,answer] of refs){
  const row={messages:[{role:'system',content:sys},{role:'user',content:user}],target:answer+'#'};
  const r=await score(row,true);
  for(const l of layers){
    const k=new Float32Array(await snapshot(keyBuffers[l]));
    for(let i=0;i<r.promptTokenCount+r.tokenCount-1;i++){
      assert(coverage[l][i]);
      samples[l]++;
      const x=k.subarray(i*W,(i+1)*W),a=orthogonal(x,l);
      if(norm(a)>1e-4*norm(x))basis[l].push(normalized(a));
    }
  }
}
for(const l of layers)log({type:'basis',l,rank:basis[l].length,samples:samples[l],
  bytes:basis[l].length*W*8,referenceBytes:read('references.json').length});
const other=read('retention.jsonl').toString().trim().split('\n').map(JSON.parse);
const cases=[...records.filter(p=>p.id.endsWith('00')),...other,leak];
assert.equal(cases.length,13);
for(const arm of ['base','trajectory','dropClosing','projected']){
  if(arm!=='base'){
    project=arm==='projected';
    const f=await fit(demos);
    assert.deepEqual(f.positions,choice.positions);
    if(arm==='dropClosing')f.d=(await fit(demos,false)).d;
    const actual=await install(f,grid[packet[4]]);
    if(arm==='trajectory')assert.deepEqual(actual,choice.gridRows[choice.idx].hashes);
    log({type:'edit',arm,actual});
  }
  for(const p of cases)log({type:'answer',arm,id:p.id,...await gen(p)});
  retentionProbe=true;
  await score({...leak,target:'36\n"'},true);
  retentionProbe=false;
  assert(margin && Number.isFinite(margin.diff));
  log({type:'margin',arm,...margin});
  assert.deepEqual(await install(null,0),baseline);
  log({type:'reset',arm,baseline});
}
for(const l of layers)keyBuffers[l].destroy();
guard();log({type:'done',engine:check()});
}finally{await session?.close();await gpu.close()}
