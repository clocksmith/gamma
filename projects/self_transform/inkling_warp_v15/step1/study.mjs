// Public development only. One model. No adapters, training, or tool calls.
import assert from 'node:assert/strict';
import {readFileSync,appendFileSync,readdirSync,existsSync} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {bootstrapNodeWebGPU,releaseNodeWebGPU} from './src/tooling/node-webgpu.js';
import {installNodeFileFetchShim} from './src/tooling/node-file-fetch.js';
import {getKernelCapabilities,initDevice} from './src/gpu/device.js';
import {setDeviceMemoryBudget,getDeviceMemorySnapshot} from './src/memory/device-budget.js';
import {getBufferPool} from './src/memory/buffer-pool.js';
import {createDopplerConfig} from './src/config/schema/index.js';
import {parseManifest} from './src/formats/rdrr/parsing.js';
import {createNodeFileArtifactStorageContext} from './src/storage/artifact-storage-context.js';
import {createPipeline} from './src/inference/pipelines/text.js';
import {resolvePrefillOptions} from './src/inference/pipelines/text/generator/session/generator-runtime.js';
import {archive,historyDigest} from './chat_state.mjs';
import {openBanks} from './divide.mjs';
import {runtime} from './partition.mjs';
import {sha,key,hashOrder,supplement} from './rivals.mjs';

const [out,sequence,...peers]=process.argv.slice(2);
const file=resolve(out,'events.jsonl');
assert(!existsSync(file) && /^[0-3]+$/.test(sequence) && new Set(sequence).size===sequence.length);
const jet=process.arch==='arm64';
assert.equal(peers.length,jet?3:1);
const now=()=>performance.now(), gib=2**30;
const log=(event,obj)=>appendFileSync(file,JSON.stringify({event,at:Date.now(),...obj})+'\n');
const read=p=>readFileSync(p,'utf8');
const amd=jet?null:'/sys/class/drm/'+readdirSync('/sys/class/drm').find(s=>
  /^card\d+$/.test(s)&&existsSync('/sys/class/drm/'+s+'/device/mem_info_gtt_total'))+'/device/mem_info_gtt_';
function guard(){
  const info=read('/proc/meminfo');
  const avail=Number(/MemAvailable:\s+(\d+)/.exec(info)[1])*1024;
  const swap=Number(/SwapFree:\s+(\d+)/.exec(info)[1])*1024;
  const gtt=jet?null:Number(read(amd+'total'))-Number(read(amd+'used'));
  if(avail<(jet?3.5:32)*gib || (!jet&&gtt<12*gib) || peers.some(id=>!existsSync('/proc/'+id))){
    log('guard',{avail,gtt,swap});process.exit(3);
  }
  return {avail,gtt,swap};
}
function activity(){
  if(jet)return Number(read('/sys/devices/platform/17000000.gpu/load'));
  const clients=new Map();
  for(const fd of readdirSync('/proc/'+peers[0]+'/fdinfo')){
    let info;
    try{info=read('/proc/'+peers[0]+'/fdinfo/'+fd);}catch{continue;}
    const id=/^drm-client-id:\s*(\d+)/m.exec(info)?.[1];
    const times=[...info.matchAll(/^drm-engine-[\w-]+:\s+(\d+) ns/gm)];
    if(id&&times.length)clients.set(id,times.reduce((x,m)=>x+Number(m[1]),0));
  }
  assert(clients.size>0);
  return [...clients.values()].reduce((x,y)=>x+y,0);
}

const model=process.env.MODEL, raw=read(resolve(model,'manifest.json'));
assert.equal(sha(raw),'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17');
assert.equal(sha(readFileSync(resolve(model,'tokenizer.json'))),'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04');
const input=read(resolve(out,'..','inputs.json'));
assert.equal(sha(input),'e3e4d0d3692926fa70709617d5b6e0ed3759a81f1d7e54d49f06865c218e8e52');
const pack=JSON.parse(input), {parts,tokens}=pack.grammar;
const blake=createRequire(import.meta.url)('blake3-wasm');
const closure=read('closure.sha256');
for(const line of closure.trim().split('\n')){
  const [h,path]=line.split('  ');assert.equal(sha(readFileSync(path)),h,path);
}
const bankID='185983deed5ef2078bf40d67b8f093a9035a500902f59240dec5d96d5e0d0847';
const started=now();
async function main(){
  console.log('[run-contract] run_name=open_desk pairs_input_spec=inputs.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=open_desk device=webgpu schedule=mixed_from_start runtime_mode=webgpu sweep_mode=live');
  guard();activity();
  setInterval(guard,250).unref();
  installNodeFileFetchShim();
  assert((await bootstrapNodeWebGPU()).ok);
  const device=await initDevice();
  assert(device&&getKernelCapabilities().hasF16&&device.features.has('timestamp-query'));
  assert.equal(device.adapterInfo.vendor,jet?'nvidia':'amd');
  assert((jet?/NVIDIA/i:/radv/i).test(device.adapterInfo.description));
  device.addEventListener('uncapturederror',e=>{log('gpu_error',{error:e.error.message});process.exit(4);});
  setDeviceMemoryBudget(device,13*gib);
  const mem=()=>{
    const m=getDeviceMemorySnapshot(device);
    assert(m.rejected===0&&m.peakBytes<=13*gib);
    return {...guard(),rss:process.memoryUsage().rss,live:m.liveBytes,peak:m.peakBytes};
  };
  const ready=()=>device.queue.onSubmittedWorkDone();
  log('setup',{sequence,node:process.version,model:sha(raw),input:sha(input),source:sha(closure),bankID,
    backend:device.adapterInfo.vendor,description:device.adapterInfo.description,arch:device.adapterInfo.architecture,
    streamed:jet,...mem()});
  const host=await openBanks(device,model,JSON.parse(raw),b=>blake.hash(b),guard,readFileSync('bank.bin'),bankID,jet);
  const pages=await runtime(device,host,guard);
  log('loaded',{elapsed:now()-started,bank:host.original,staged:host.hostCount,resident:host.gpuCount,...mem()});
  const audit=async phase=>log('audit',{phase,...await host.audit(),...mem()});
  await audit('before');
  let position=0,calls=0,marks=0,width=0;
  const layerAt=s=>s<6?s:s<42?6+(s-6)%12:s-24;
  globalThis.study={begin:0,end:48,includes:i=>Number.isInteger(i)&&i>=0&&i<24,
    hot:()=>false,guard,select:pages.select,process:pages.process,
    restricted(layer){
      assert.equal(layer,layerAt((calls-1)%48));
      return 'original';
    },
    mark(rec,flag,p,n){
      assert.equal(p,position);assert.equal(flag,marks%2);
      if(flag){
        assert.equal(width,n);assert.equal(2*calls,48*(marks+1));position+=n;
        if(n>=32&&Math.floor(p/512)!==Math.floor(position/512))
          log('progress',{position,elapsed:now()-started,...mem()});
      }else width=n;
      marks++;
    },
    qkv(rec,layer,slot,n,p){
      const step=calls%48;
      assert.equal(layer,layerAt(step));
      assert.equal(slot,step<18||step>=42?layer:step+6);
      assert.equal(n,width);assert.equal(p,position);calls++;
    }
  };
  const manifest=parseManifest(raw);
  const pipe=await createPipeline(manifest,{gpu:{device},
    runtimeConfig:createDopplerConfig({runtime:{inference:{
      generation:{disableMultiTokenDecode:true},session:{prefillTokenChunkSize:64,decodeLoop:{rollback:'delta'}}
    }}}).runtime,storage:createNodeFileArtifactStorageContext(model,manifest,{verifyHashes:true})});
  await ready();
  log('pipeline',{elapsed:now()-started,...mem()});
  const gen=pipe.generator,state=gen._state;
  const opts=resolvePrefillOptions(state,{useChatTemplate:false,temperature:0,seed:0,profile:false});
  const stats=(n)=>{
    const s=pages.stats();
    assert.equal(s.tail,0);assert.equal(s.prompt,calls);assert.equal(s.inputs,48*n);
    assert.equal(s.totalRoutes,8*s.inputs);assert.equal(calls,24*marks);
    return {visits:s.inputs,upload:s.upload,routes:s.order,dispatchGroups:s.groups};
  };
  const reset=async()=>{
    pipe.reset();pages.reset();guard();await ready();position=calls=marks=width=0;
  };
  const push=async ids=>{
    assert(ids.length&&position+ids.length<=8192);
    const h=await gen._prefillInputIdsToHidden(ids,{...opts});
    await gen._commitPrefillHiddenChunk(h);await ready();
  };
  const choose=async(ids,options)=>{
    const row=await gen._prefillInputIdsToLogits(ids,{...opts});
    await ready();
    assert(row.length>200010);
    const scores=options.map(w=>row[tokens[w]]);
    let unrestricted=0;
    for(let k=0;k<row.length;k++){
      assert(Number.isFinite(row[k]));if(row[k]>row[unrestricted])unrestricted=k;
    }
    const chosen=options[scores.indexOf(Math.max(...scores))];
    const hash=sha(Buffer.from(row.buffer,row.byteOffset,row.byteLength));
    return {chosen,hash,scores,unrestricted};
  };
  const cache=async(ids,name)=>{
    assert.equal(position,ids.length);
    const ticket=key([name,sha(input),sha(raw),bankID,key(ids)]);
    return {ticket,ids,snap:await archive(device,state,ids,ticket)};
  };
  async function restore(item,check=false){
    await reset();await item.snap.restore(item.ids,item.ticket);
    position=item.snap.n;
    if(check)assert.equal(await historyDigest(device,state,position),item.snap.signature);
  }
  async function prepare(h,d,arm,base){
    const profile=pack.arms[d];
    const ids=base?profile[arm]:pack.chats[h];
    const before=activity(),t=now();
    if(base)await restore(base);else await reset();
    const warm=now();
    await push(ids);
    const wall=now(), usage=stats(ids.length);
    const item=await cache(base?[...base.ids,...ids]:ids,[h,d,arm]);
    log('prefix',{h,d,arm,tokens:ids.length,n:position,restore:warm-t,prefill:wall-warm,save:now()-wall,
       bytes:item.snap.size,kv:item.snap.history,signature:item.snap.signature,...usage,before,after:activity(),...mem()});
    return item;
  }
  async function decide(h,d,arm,item,i,phase,rank,direct=false){
    const q=pack.cases[i],profile=pack.arms[d],before=activity(),t=now();
    if(!direct)await restore(item);
    else{pages.reset();calls=marks=0;}
    const fresh=now();
    const info=supplement(arm,profile,q.text);
    const filled=now(),inputIds=[...info.ids,...q.ids,...parts[0]];
    const action=await choose(inputIds,['ask','stop','run']);
    const first=now(),fields=[action],emitted=[...parts[0]];
    if(action.chosen==='run'){
      for(const [n,opts] of [[1,['unit','full']],[2,['local','cloud']]]){
        const more=[tokens[fields.at(-1).chosen],...parts[n]];
        emitted.push(...more);fields.push(await choose(more,opts));
      }
    }
    const tail=[tokens[fields.at(-1).chosen],...parts[3]];
    emitted.push(...tail);
    await push(tail);
    const done=now(), outcome=fields.map(f=>f.chosen);
    const n=info.ids.length+q.ids.length+emitted.length;
    assert.equal(position,item.snap.n+n);
    const answer={outcome,hashes:fields.map(f=>f.hash)};
    log('decision',{h,d,arm,i,phase,rank,...answer,fields,selected:info.selected,added:info.n,
      suffix:info.ids.length,output:emitted.length,question:q.ids.length,n,
      load:fresh-t,retrieval:filled-fresh,first:first-t,wall:done-t,...stats(n),before,after:activity(),...mem()});
    return {...answer,turn:[...q.ids,...emitted]};
  }
  async function probe(h,d,arm,item,phase){
    const report=[];
    for(const q of pack.recall){
      await restore(item);
      const tail=arm==='short'?supplement(arm,pack.arms[d],q.text).ids:[];
      const ids=[...tail,...q.ids];
      report.push(await choose(ids,q.options));stats(ids.length);
    }
    log('recall',{h,d,arm,phase,report});return report;
  }
  // Discard only the temporary policy. Retain the public ticket and the actual
  // constrained reply. Compare with an independent replay of those same tokens.
  async function commitTurn(base,h,d,arm,decision,i){
    const turn=decision.turn, before=activity(),t=now();
    await restore(base);
    const load=now();await push(turn);
    const done=now(), usage=stats(turn.length);
    const digest=await historyDigest(device,state,position);
    const checked=now();
    await restore(base,true);await push(turn);
    const again=await historyDigest(device,state,position);
    assert.equal(digest,again);
    log('repair',{h,d,arm,i,digest,n:turn.length,restore:load-t,rebuild:done-load,hash:checked-done,
      replay:now()-checked,...usage,before,after:activity(),...mem()});
  }
  try{
    for(const h of [...sequence].map(Number)){
      const base=await prepare(h,null,'chat',null);
      const original=await probe(h,null,'chat',base,'old');
      const desks=(h+(+jet))%2?[1,0]:[0,1];
      for(const d of desks){
        const order=hashOrder(pack.cases.length,[16001,h,d]);
        const arms=(h+d+(+jet))%2?['short','full']:['full','short'];
        const snaps={},first={};
        for(const arm of arms){
          const item=snaps[arm]=await prepare(h,d,arm,base);
          first[arm]=await decide(h,d,arm,item,order[0],'direct',0,true);
          await commitTurn(base,h,d,arm,first[arm],order[0]);
          await restore(item,true);
          await probe(h,d,arm,item,'active');
        }
        for(const [rank,i] of order.entries()){
          for(const arm of rank%2?[...arms].reverse():arms){
            const row=await decide(h,d,arm,snaps[arm],i,'warm',rank);
            if(!rank)assert.deepEqual(row,first[arm]);
          }
        }
        for(const arm of arms)snaps[arm].snap.destroy();
        await restore(base,true);
        assert.deepEqual(await probe(h,d,'chat',base,'reset'),original);
        log('doneDesk',{h,d,...mem()});
      }
      base.snap.destroy();log('doneChat',{h,...mem()});
    }
    await reset();await audit('after');
  }finally{
    await pipe.unload();const pool=getBufferPool();
    pool.clearPool();await pool.settleDeferredDestruction();
    pages.destroy();host.destroy();
  }
  await ready();log('complete',{elapsed:now()-started,...mem()});device.destroy();
}
main().finally(async()=>{await releaseNodeWebGPU();}).catch(e=>{
  console.error(e.stack??e);log('error',{message:String(e.message).slice(0,480)});process.exitCode=1;
}).finally(()=>setImmediate(()=>process.exit(process.exitCode??0)));
