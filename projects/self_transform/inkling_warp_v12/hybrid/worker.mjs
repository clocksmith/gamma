// One process and one private CPU-software device. No changes to Doppler sources.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
import {connect} from './session.mjs';
import {sites,width,height,key,hex} from './parse12.mjs';

const pins={
  'gpu/weight-buffer.js':'dd7337d2124c64a87b176c3da98113e39a6a43fe2dd3ca5c7207ff4206867edb',
  'gpu/device.js':'116641de99a4c12b7aac04fe4c5005935952c604e1341c3b56150161f8ffb988',
  'gpu/tensor.js':'732b00eacd2a946ee1bf3521795d7722ca0379d24a278ee5c47c9e98bf030a5c',
  'gpu/kernels/matmul.js':'0798904f11efda21010831d544a053c1025be9a3fefdf5f1302031234fc83aa7',
  'inference/pipelines/text/lora-apply.js':'81a0d88ec0c8f62457b95f80b9b950f56513e2b61f234d03231554c9b1fa28d2',
  'config/lora-layouts.js':'872390bb11ec5d86072aede729b401594a2eb37cb761a9b5f58ba8333678fcc7',
  'config/lora-layouts.json':'1c6327ca5acd8d4162b0120f9e93d7f64ac9a3c251f18a17a36615ac54448cba',
  'memory/buffer-pool.js':'1d997b330b9b329b0922436cb783825a20ab8b58af83c0a332d4b09a8349902c',
  'tooling/node-file-fetch.js':'e72c680546e4004035b8b67e11be45cd303dbe01ae8bb8dd830b169150cb5fab'
};
const read=readFileSync;
// Standard output is reserved for the framing protocol.
for(const k of ['log','debug','info'])console[k]=console.error;
const stream=process.stdin[Symbol.asyncIterator]();
let rest=Buffer.alloc(0);
async function take(n){
  assert(Number.isSafeInteger(n)&&n>=0&&n<=16*1024*1024);
  const b=Buffer.allocUnsafeSlow(n);
  let i=0;
  while(i<n){
    if(rest.length===0){
      const r=await stream.next();
      assert(!r.done,'truncated request');
      rest=r.value;
    }
    const m=Math.min(rest.length,n-i);
    rest.copy(b,i,0,m);
    rest.fill(0,0,m);
    rest=rest.subarray(m);
    i+=m;
  }
  return b;
}
async function write(b){
  return new Promise((ok,no)=>process.stdout.write(b,(e)=>e?no(e):ok()));
}
async function reply(obj,b=null){
  const header=Buffer.from(JSON.stringify({...obj,size:b?.length??0}));
  const n=Buffer.alloc(4);
  n.writeUInt32LE(header.length);
  await write(Buffer.concat([n,header]));
  if(b)await write(b);
}

const t0=performance.now();
const dir=path.resolve(process.env.DOPPLER_DIR),base=path.resolve(process.env.WEBGPU_DIR);
const url=p=>pathToFileURL(path.resolve(dir,'src',p)).href;
assert.equal(process.env.VK_ICD_FILENAMES,'/usr/share/vulkan/icd.d/lvp_icd.json');
assert.equal(process.env.VK_DRIVER_FILES,process.env.VK_ICD_FILENAMES);
assert.equal(JSON.parse(read(path.resolve(dir,'package.json'))).version,'0.2.10');
assert.equal(JSON.parse(read(path.resolve(base,'package.json'))).version,'0.4.0');
for(const [p,h] of Object.entries(pins))assert.equal(hex(read(path.resolve(dir,'src',p))),h,p);
const {globals,create}=await import(pathToFileURL(path.resolve(base,'index.js')));
Object.assign(globalThis,globals);
const {installNodeFileFetchShim}=await import(url('tooling/node-file-fetch.js'));
installNodeFileFetchShim();
const gpu=create(['backend=vulkan']);
const adapter=await gpu.requestAdapter();
assert(adapter);
const ad=adapter.info;
const details=[ad.vendor,ad.device,ad.architecture,ad.description].join(' ');
assert(ad.isFallbackAdapter||/llvmpipe|lavapipe|software/i.test(details));
const device=await adapter.requestDevice();
const faults=[];
device.addEventListener('uncapturederror',e=>{faults.push(e.error.message);console.error(e.error.message)});
const {setDevice}=await import(url('gpu/device.js'));
setDevice(device,{adapterInfo:ad});
const {createTensor}=await import(url('gpu/tensor.js'));
const {createWeightBuffer,isWeightBuffer}=await import(url('gpu/weight-buffer.js'));
const {getBufferPool,releaseBuffer}=await import(url('memory/buffer-pool.js'));
const {runMatmul}=await import(url('gpu/kernels/matmul.js'));
const {applyLoRA}=await import(url('inference/pipelines/text/lora-apply.js'));
const U=GPUBufferUsage;
const maxM=900;
const tile=16;
const slice=4*width*tile;
const src=(size)=>device.createBuffer({size,usage:U.STORAGE|U.COPY_SRC|U.COPY_DST});
const staging=device.createBuffer({size:Math.max(slice,4*maxM*height),usage:U.MAP_READ|U.COPY_DST});
const inputs=src(4*maxM*width);
const workspace=staging.size+inputs.size;
const fields=new Map(),lo=new Map(),packets=new Map();
let api=null,busy=false;
let opening=null;
const exclusive=()=>!busy;
const shade=read('gqa12.wgsl');
const hash=read('merkle_sha256.wgsl');
const cycle=read('cycle.inc');
const diagnostics=()=>({unhandled:[...faults],pool:getBufferPool().getStats(),peakKiB:process.resourceUsage().maxRSS});
function setup(rows,cols,name,buffer=src(rows*cols*4)){
  const w=createWeightBuffer(buffer,'f32','row',[rows,cols],name);
  assert(isWeightBuffer(w)&&w.buffer===buffer);
  return w;
}

async function readDevice(buffer,offset,n){
  assert(n<=staging.size && offset+n<=buffer.size);
  const encoder=device.createCommandEncoder();
  encoder.copyBufferToBuffer(buffer,offset,staging,0,n);
  device.queue.submit([encoder.finish()]);
  await staging.mapAsync(GPUMapMode.READ,0,n);
  try{return Buffer.from(new Uint8Array(staging.getMappedRange(0,n)))}
  finally{staging.unmap()}
}
async function allWords(){
  const h=createHash('sha256');
  h.update(Buffer.from('Inkling explicit FP32 grid 1\0'));
  for(const k of sites){
    const head=Buffer.alloc(9);
    head.writeUInt8(k,0);head.writeUInt32LE(height,1);head.writeUInt32LE(width,5);
    h.update(head);
    const b=fields.get(k).buffer;
    for(let at=0;at<b.size;at+=slice){
      const part=await readDevice(b,at,slice);
      h.update(part);part.fill(0);
    }
  }
  return h.digest('hex');
}
async function project(id,M,labels,raw){
  assert(api&&fields.has(id)&&M>0&&M<=maxM&&Number.isInteger(M)&&raw.length===4*M*width);
  assert(labels.length===new Set(labels).size&&(!labels.length||api.state()===''));
  busy=true;
  device.queue.writeBuffer(inputs,0,raw);
  const A=createTensor(inputs,'f32',[M,width],'inkling-gqa');
  let out;
  try{
    out=await runMatmul(A,fields.get(id),M,height,width,{outputDtype:'f32',transposeB:true,role:'o_proj',layerIdx:id});
    for(const tag of labels){
      const v=lo.get(tag).get(id);
      const prior=out;
      out=await applyLoRA(A,prior,v,{M,N:height,K:width},x=>x,null);
      assert(out.buffer!==prior.buffer);
      releaseBuffer(prior.buffer);
    }
    // Doppler applies its residual add over M*N. This is a flat tensor
    // in that path. The plain matrix product keeps the row dimension.
    assert.deepEqual(Array.from(out.shape),labels.length?[M*height]:[M,height]);
    assert.equal(out.dtype,'f32');
    const b=await readDevice(out.buffer,0,4*M*height);
    return b;
  }finally{
    if(out)releaseBuffer(out.buffer);
    busy=false;
  }
}
await reply({kind:'ready',backend:details,node:process.version,device_ms:performance.now()-t0,workspace,pins});
while(true){
  const n=(await take(4)).readUInt32LE();
  assert(n>0&&n<=1048576);
  const m=JSON.parse((await take(n)).toString());
  const {kind}=m;
  const t=performance.now();
  let data=null,report={};
  if(kind==='weights'){
    assert(!api&&!fields.has(m.site)&&sites.includes(m.site));
    const w=setup(height,width,'model.layers.'+m.site+'.self_attn.o_proj.linear.weight');
    const h=createHash('sha256');
    for(let off=0;off<w.buffer.size;off+=slice){
      const b=await take(slice);
      h.update(b);
      device.queue.writeBuffer(w.buffer,off,b);
      b.fill(0);
    }
    fields.set(m.site,w);
    await device.queue.onSubmittedWorkDone();
    report={sha:h.digest('hex'),bytes:w.buffer.size};
  }else if(kind==='bind'){
    assert(!api&&fields.size===3);
    for(const [tag,b64] of Object.entries(m.packets))packets.set(tag,Buffer.from(b64,'base64'));
    const expected=new Map(Object.entries(m.roots));
    api=await connect({device,weights:fields,expected,checkIdle:exclusive,shader:shade,hashShader:hash,cycle});
    opening=await allWords();
    assert.equal(opening,m.root);
    report={resident:api.resident,returnBytes:api.returnBytes,refs:api.refs,ms:api.startup_ms,opening,
            packetBytes:[...packets.values()].reduce((n,b)=>n+b.length,0)};
  }else if(kind==='factors'){
    assert(api&&!lo.has(m.tag)&&[1,2,4].includes(m.rank));
    const layers=new Map();
    const h=createHash('sha256');
    for(const k of sites){
      const a=setup(m.rank,width,'peft_a'),b=setup(height,m.rank,'peft_b');
      for(const v of [a,b]){
        const f=await take(v.buffer.size);
        h.update(f);
        device.queue.writeBuffer(v.buffer,0,f);
      }
      layers.set(k,{a,b,rank:m.rank,scale:1,weightsLayout:'peft'});
    }
    await device.queue.onSubmittedWorkDone();
    lo.set(m.tag,layers);
    report={sha:h.digest('hex'),rank:m.rank};
  }else if(kind==='move'){
    const action=m.stack.map(tag=>packets.get(tag));
    const stats=await api.move(action);
    const current=api.state();
    if(!stats.code)assert.equal(current,key(action));
    report={current,...stats};
  }else if(kind==='matmul'){
    data=await project(m.site,m.rows,m.adapters,await take(4*m.rows*width));
    report={current:api.state()};
  }else if(kind==='finish'){
    assert.equal(api.state(),'');
    const closing=await allWords();
    assert.equal(closing,opening);
    report={closing,...diagnostics()};
  }else throw Error('unknown request');
  assert.deepEqual(faults,[]);
  await reply({kind,...report,device_ms:performance.now()-t},data);
  if(kind==='finish')break;
}
api.dispose();
for(const w of fields.values())w.buffer.destroy();
for(const layers of lo.values())for(const v of layers.values()){v.a.buffer.destroy();v.b.buffer.destroy()}
inputs.destroy();staging.destroy();setDevice(null);device.destroy();
await stream.return?.();
process.exit(0);
