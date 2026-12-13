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
const prompts=Object.fromEntries(tasks.map(x=>[x,read(x+'/evaluation.jsonl').toString().trim().split('\n').map(JSON.parse)]));
const existing=fs.existsSync(file)?read(file).toString().trim().split('\n').filter(Boolean).map(JSON.parse):[];
const done=(task,arm,p)=>existing.some(x=>x.type==='answer'&&x.id===p.id&&x.task===task&&x.arm===arm);
try{
 const access=await gpu.open({model,mode:'whole-model',manifestBytes:raw});
 await configureDeviceMemoryBudget({maxBytes:24*1024**3});
 log({type:'open',pin,engine:DOPPLER_VERSION,start,source:hash(read('walk.mjs'))});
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
async function fit(rows) {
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
    for (const j of pos) {
      const at = r.promptTokenCount - 1 + j;
      const a = embedding(r.targetTokenIds[j]),
        b = embedding(competitors[j]);
      for (const l of layers) {
        assert(coverage[l][at]);
        const v = normalized(keys[l].subarray(at * W, (at + 1) * W));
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
const selections = [];
for (const r of existing) {
  if (r.type === "open") assert.equal(r.source, hash(read("walk.mjs")));
  if (r.type === "sites") assert.deepEqual(r.baseline, baseline);
}
for (const task of tasks) {
  const rows = read(task + "/train.jsonl")
    .toString()
    .trim()
    .split("\n")
    .slice(0, 4)
    .map((x) => {
      const { messages } = JSON.parse(x);
      const target = messages.pop().content;
      return { messages, target };
    });
  const program = pack(rows, 0);
  assert.deepEqual(unpack(program), rows);
  const prior = existing.filter((r) => r.type === "choice" && r.task === task);
  if (prior.length) {
    assert.equal(prior.length, 1);
    assert.equal(pack(rows, prior[0].idx).toString("hex"), prior[0].packet);
    selections.push(prior[0]);
    continue;
  }
  const fit0 = await fit(rows);
  const gridRows = [{ s: 0, losses: fit0.losses, hashes: baseline }];
  for (const s of grid.slice(1)) {
    const hashes = await install(fit0, s),
      losses = [];
    for (const row of rows) losses.push(-(await score(row, false)).meanLogProb);
    gridRows.push({ s, losses, hashes });
    log({ type: "support", task, s, losses });
  }
  assert.deepEqual(await install(null, 0), baseline);
  const sum = (x) => x.losses.reduce((a, b) => a + b, 0);
  const idx = gridRows.reduce(
    (best, r, i) => (sum(r) < sum(gridRows[best]) ? i : best),
    0,
  );
  const packet = pack(rows, idx);
  const choice = {
    task,
    packet: packet.toString("hex"),
    positions: fit0.positions,
    gridRows,
    idx,
  };
  log({ type: "choice", ...choice });
  selections.push(choice);
}
for (const choice of selections) {
  const { task, gridRows, idx } = choice;
  const packet = Buffer.from(choice.packet, "hex");
  const fit1 = await fit(unpack(packet));
  assert.deepEqual(fit1.positions, choice.positions);
  const actual = await install(fit1, grid[packet[4]]);
  assert.deepEqual(actual, gridRows[idx].hashes);
  log({ type: "rebuild", task, actual });
  for (const p of prompts[task]) {
    if (done(task, "trajectory", p)) continue;
    const row = await gen(p);
    log({
      type: "answer",
      task,
      arm: "trajectory",
      id: p.id,
      suite: p.suite,
      ...row,
    });
  }
  assert.deepEqual(await install(null, 0), baseline);
  log({ type: "restored", task, baseline });
}
for (const l of layers) keyBuffers[l].destroy();
const off = await gen(prompts[tasks[0]][0]);
log({ type: "done", off, engine: check() });

}finally{await session?.close();await gpu.close()}
