// Copied into a pinned, disposable Doppler tree by prepare.py.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,readdirSync,appendFileSync,existsSync} from 'node:fs';
import {resolve} from 'node:path';
import {createDopplerConfig} from './src/config/schema/index.js';
import {parseManifest} from './src/formats/rdrr/parsing.js';
import {getKernelCapabilities,initDevice} from './src/gpu/device.js';
import {createPipeline} from './src/inference/pipelines/text.js';
import {getBufferPool} from './src/memory/buffer-pool.js';
import {getDeviceMemorySnapshot,setDeviceMemoryBudget} from './src/memory/device-budget.js';
import {createNodeFileArtifactStorageContext} from './src/storage/artifact-storage-context.js';
import {installNodeFileFetchShim} from './src/tooling/node-file-fetch.js';
import {bootstrapNodeWebGPU, releaseNodeWebGPU} from './src/tooling/node-webgpu.js';

// DOPPLER_COUNTERS

const sum = xs=>xs.reduce((a,b)=>a+b,0);
const sha = data=>createHash('sha256').update(data).digest('hex');
const json = x=>sha(JSON.stringify(x));
const gib=2**30;
const [mode,depth,folder,...peers]=process.argv.slice(2);
const stage=Number(depth);
assert(['probe','check','measure'].includes(mode) && [0,1,2].includes(stage));
assert(peers.length===2 && new Set(peers).size===2 && peers.every(s=>/^\d+$/.test(s)));
const gtt = gttPath();
assert(gtt);
const begin=[0,6,42][stage], end=[6,42,48][stage];
const includes=i=>i>=[0,6,18][stage] && i<[6,18,24][stage];
const file=resolve(folder,'stage'+stage+'.jsonl');
assert(!existsSync(file));
function log(event,obj) {
  appendFileSync(file,JSON.stringify({event,stage,...obj})+'\n');
}
function guard() {
  const h=hostMemory(gtt);
  if(h.gttFree<12*gib || h.ramAvailable<32*gib){
    log('guard',h); process.exit(3);
  }
  return h;
}
const root=process.env.MODEL;
const raw=readFileSync(resolve(root,'manifest.json'),'utf8');
assert.equal(sha(raw),'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17');
const packet=readFileSync('../inkling_warp_v14/task_packets/rank1.bin');
assert.equal(sha(packet),'5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197');
assert.equal(sha(packet.subarray(0,-32)),packet.subarray(-32).toString('hex'));
const R=readFileSync('reports/inkling-verification-20261206/verify-timing-0-64.jsonl','utf8');
const prior=R.trim().split('\n').map(s=>JSON.parse(s)).find(x=>x.type==='decode-request'&&x.width===0&&x.workload==='short');
assert.equal(json(prior.tokenIds),'a64280df83281cff3593f95f24fa6850d2d7f4b2430e999c5a1c78cda151cbfd');
const ids=prior.tokenIds.slice(0,mode==='measure'?32:2);
const clocks=()=>peers.map(id=>engineNs(id));
const reportPath=(stage,arm)=>resolve(folder,'slice'+stage+'-'+arm+'.dat');
const N=ids.length, H=2304*4;
const size=i=>i===0?13:1;
function index(p,n){
  const i=p===0?0:p-12;
  assert(i>=0&&i<N && n===size(i));
  return i;
}
const arms=['base','zero','active'];

async function main(){
  console.log('[run-contract] run_name=st15_gpu pairs_input_spec=Doppler_weather resume_from=none resume_stage=none decode=greedy eval_dataset_paths=weather_development device=webgpu schedule=mixed_from_start runtime_mode=webgpu sweep_mode=live');
  guard(); clocks();
  setInterval(guard,100).unref();
  installNodeFileFetchShim();
  assert((await bootstrapNodeWebGPU()).ok);
  const device=await initDevice(), cap=getKernelCapabilities();
  assert(device && cap.hasF16 && device.features.has('timestamp-query'));
  assert.equal(device.adapterInfo.vendor,'amd');
  assert(/radv/i.test(device.adapterInfo.description));
  device.addEventListener('uncapturederror',e=>{log('gpu_error',{message:e.error.message});process.exit(4);});
  setDeviceMemoryBudget(device,13*gib);
  const memory=()=>{
    const m=getDeviceMemorySnapshot(device);
    return {...guard(),live:m.liveBytes,peak:m.peakBytes,rejected:m.rejected};
  };
  log('setup',{mode,node:process.version,hash:sha(raw),packet:sha(packet),trace:json(ids),
    gpu:device.adapterInfo.description,vendor:device.adapterInfo.vendor,arch:device.adapterInfo.architecture,...memory()});
  const queue=device.queue;
  const ready=()=>queue.onSubmittedWorkDone();
  const U=GPUBufferUsage;
  function buffer(n,usage=U.STORAGE|U.COPY_DST|U.COPY_SRC){
    return device.createBuffer({size:n,usage,label:'st15'});
  }
  function upload(data,uniform=false){
    const b=buffer(data.byteLength,uniform?U.UNIFORM|U.COPY_DST:undefined);
    queue.writeBuffer(b,0,data);return b;
  }
  async function readback(buffers){
    const length=sum(buffers.map(b=>b.size));
    const b=buffer(length,U.MAP_READ|U.COPY_DST),enc=device.createCommandEncoder();
    let p=0;
    for(const x of buffers){enc.copyBufferToBuffer(x,0,b,p,x.size);p+=x.size;}
    queue.submit([enc.finish()]);
    await b.mapAsync(GPUMapMode.READ);
    const copy=Buffer.from(b.getMappedRange().slice(0));
    b.unmap();b.destroy();return copy;
  }
  const shader=device.createShaderModule({code:readFileSync('rank1.wgsl','utf8')});
  const side=await device.createComputePipelineAsync({layout:'auto',compute:{module:shader,entryPoint:'main'}});
  const coeff=Float32Array.from(new Int8Array(packet.buffer,packet.byteOffset+8,12032));
  const factors=upload(coeff),zero=upload(new Float32Array(4),true);
  const scales=Array.from({length:24},(_,l)=>Float32Array.from([0,1,2,3],k=>
    Number(packet.readBigInt64LE(8+14464+15*(4*l+k)))/2**38));
  assert(scales.flatMap(x=>[...x]).every(x=>x!==0));
  const gains=scales.map(a=>upload(a,true));
  const layout=side.getBindGroupLayout(0);
  function dispatch(rec,layer,m,list,arm){
    const bind=device.createBindGroup({layout,entries:[...list,factors,arm==='zero'?zero:gains[layer]]
      .map((buffer,binding)=>({binding,resource:{buffer}}))});
    if(rec){rec.recordDispatch(side,bind,[m,3,1],'st15_qkv');return;}
    const e=device.createCommandEncoder(), p=e.beginComputePass();
    p.setPipeline(side);p.setBindGroup(0,bind);p.dispatchWorkgroups(m,3,1);p.end();
    queue.submit([e.finish()]);
  }
  // All integer dot products in these tests are exactly representable.
  for(const arm of ['active','zero']){
    const xs=[0,1,2].map(k=>Float32Array.from({length:4608},(_,i)=>((i*17+k*13)%53)-26));
    const list=[...xs.map(x=>upload(x)),...[3072,1024,1024].map(n=>upload(new Float32Array(2*n).fill(.125)))];
    dispatch(null,11,2,list,arm);
    const data=await readback(list.slice(3));
    let start=0,at=0,err=0;
    for(let k=0;k<3;k++){
      const width=k===0?3072:1024;
      for(let b=0;b<2;b++){
        let dot=0;
        for(let i=0;i<2304;i++) dot+=coeff[start+width+i]*xs[k][2304*b+i];
        for(let j=0;j<width;j++){
          const ref=.125+(arm==='zero'?0:dot*scales[11][k]*coeff[start+j]);
          err=Math.max(err,Math.abs(ref-data.readFloatLE(at)));at+=4;
        }
      }
      start+=width+2304;
    }
    assert(at===data.length && err<1e-4,'rank1 arithmetic '+err);
    list.forEach(q=>q.destroy());
    log('math',{arm,err});
  }
  if(mode==='probe'){
    await ready();log('complete',memory());device.destroy();return;
  }
  const qs=device.createQuerySet({type:'timestamp',count:2*N});
  const sink=buffer(N*16,U.QUERY_RESOLVE|U.COPY_SRC);
  let current='base', calls=0, hits=0, marks=0, immediate=0;
  const inputs={};
  if(stage>0){
    const before=readFileSync(resolve(folder,'stage'+(stage-1)+'.jsonl'),'utf8').trim().split('\n').map(s=>JSON.parse(s));
    assert.equal(before.at(-1).event,'complete');
    for(const arm of arms){
      const text=readFileSync(reportPath(stage-1,arm));
      const last=before.find(r=>r.event==='boundary'&&r.arm===arm);
      assert.equal(sha(text),last.sha);
      let p=0;
      inputs[arm]=ids.map((_,i)=>Array.from({length:stage===1?2:4},()=>{
        const end=p+size(i)*H;
        const b=upload(text.subarray(p,end));p=end;return b;
      }));
      assert.equal(p,text.byteLength);
    }
  }
  const outputs=stage===2?[]:ids.map((_,i)=>Array.from({length:stage===0?2:4},()=>buffer(H*size(i))));
  const issue=(rec,fn)=>{
    if(rec){fn(rec.getEncoder());return;}
    const e=device.createCommandEncoder();fn(e);queue.submit([e.finish()]);
  };
  globalThis.study={begin,end,includes,guard,
    incoming(p,n){return inputs[current][index(p,n)];},
    outgoing(rec,p,n,list){
      const bs=outputs[index(p,n)];
      assert.equal(list.length,bs.length);
      issue(rec,e=>list.forEach((b,j)=>e.copyBufferToBuffer(b,0,bs[j],0,bs[j].size)));
    },
    mark(rec,flag,p,n){
      const id=2*index(p,n)+flag;
      assert.equal(marks++,id);
      issue(rec,e=>e.beginComputePass({timestampWrites:{querySet:qs,beginningOfPassWriteIndex:id}}).end());
    },
    qkv(rec,layer,n,list){
      assert(includes(layer));calls++;
      if(!rec)immediate++;
      if(current==='base')return;
      dispatch(rec,layer,n,list,current);hits++;
    }
  };
  const manifest=parseManifest(raw);
  const started=performance.now();
  const pipe=await createPipeline(manifest,{
    gpu:{device},runtimeConfig:createDopplerConfig({runtime:{inference:{
      generation:{disableMultiTokenDecode:true},session:{prefillTokenChunkSize:64,decodeLoop:{rollback:'delta'}}
    }}}).runtime,storage:createNodeFileArtifactStorageContext(root,manifest,{verifyHashes:true})
  });
  await ready();
  log('load',{ms:performance.now()-started,...memory()});
  const prompt=pipe.tokenizer.encode('Write a short note to a friend about the weather this weekend.');
  assert.equal(json(prompt),prior.inputSha256);
  const suppressTokenIds=[...new Set([...(pipe.modelConfig.stopTokenIds??[]),pipe.tokenizer.getSpecialTokens?.()?.eos].filter(Number.isInteger))];
  const generator=pipe.generator;
  const sample=generator._sampleNextTokenFromLogits.bind(generator);
  let top=[], checks=[], checkOutput=false;
  generator._sampleNextTokenFromLogits=function(logits,history,opts){
    const id=sample(logits,history,opts);
    const i=top.length;
    if(checkOutput)checks.push(sha(Buffer.from(logits.buffer,logits.byteOffset,logits.byteLength)));
    top.push(id);return ids[i];
  };
  const evidence={};
  async function measure(arm,kind,pair){
    current=arm;
    checkOutput=kind==='verify';
    top=[];checks=[];calls=0;hits=0;marks=0;immediate=0;
    pipe.reset();guard();await ready();
    const w=clocks(), t0=performance.now();
    const result=await pipe.generateTokenIds('',{inputIds:prompt,useChatTemplate:false,temperature:0,topK:1,topP:1,seed:0,
      maxTokens:N,repetitionPenalty:1,suppressTokenIds,profile:false,speculation:null});
    await ready();
    const wall=performance.now()-t0;
    const other=clocks().map((q,i)=>Number(q-w[i]));
    assert.deepEqual(result.tokenIds,ids,'teacher-forced sequence');
    assert.equal(top.length,N);
    assert.equal(calls,(end-begin)*N);
    assert.equal(hits,arm==='base'?0:calls);
    assert.equal(marks,2*N);
    const enc=device.createCommandEncoder();
    enc.resolveQuerySet(qs,0,2*N,sink,0);
    queue.submit([enc.finish()]);
    const b=await readback([sink]);
    const spans=ids.map((_,i)=>Number(b.readBigUInt64LE(i*16+8)-b.readBigUInt64LE(i*16))/1e6);
    assert(spans.every(x=>x>0 && x<wall),'timestamps');
    if(stage===2 && arm!=='active')assert.deepEqual(top,ids,'unmodified replay');
    if(checkOutput){
      const h=json(checks);
      evidence[arm]=h;
      if(arm==='zero')assert.equal(h,evidence.base,'zero changed logits');
      if(arm==='active')assert.notEqual(h,evidence.base,'active had no effect');
      if(stage<2){
        const data=await readback(outputs.flat());
        writeFileSync(reportPath(stage,arm),data,{flag:'wx',mode:0o600});
        log('boundary',{arm,sha:sha(data),bytes:data.length});
      }
    }
    log('row',{kind,pair,arm,wall,spans,gpu:sum(spans),top:json(top),
      logitDigest:checkOutput?evidence[arm]:null,matched:stage===2?top.filter((q,i)=>q===ids[i]).length:null,
      calls,hits,immediate,other,...memory()});
    console.log(stage,kind,pair,arm,wall.toFixed(2),sum(spans).toFixed(2),other);
  }
  try {
    for(const arm of arms)await measure(arm,'verify',0);
    if(mode==='measure'){
      for(let i=0;i<6;i++){
        await measure('base','noise1',i);
        await measure('base','noise2',i);
      }
      // Two independently randomized complete permutation sets. Python random seed 159356773708930.
      const orders=['zba', 'baz', 'abz', 'bza', 'zab', 'azb', 'abz', 'zab', 'zba', 'azb', 'baz', 'bza'];
      for(const [i,key] of orders.entries()){
        for(const s of key)await measure(({b:'base',z:'zero',a:'active'})[s],'matched',i);
      }
    }
  } finally {
    await pipe.unload();
    const pool=getBufferPool();
    pool.clearPool();await pool.settleDeferredDestruction();
  }
  await ready();log('complete',memory());
  device.destroy();
}

main().finally(async()=>{console.log("release");await releaseNodeWebGPU();console.log("released");}).catch(e=>{
  console.error(e.stack??e);log('error',{message:String(e.message).slice(0,450)});
  process.exitCode=1;
}).finally(()=>setImmediate(()=>process.exit(process.exitCode??0)));
