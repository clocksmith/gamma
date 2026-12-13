const tick=()=>performance.now();
const support=JSON.parse(read('supports.json'));
const requests=read('prompts.jsonl').toString().trim().split('\n').map(JSON.parse);
assert(requests.length===56 && requests.every(p=>!('expected' in p)));
const leakage=JSON.parse(read('diagnostic.json')).leak;
const prev=fs.existsSync(file)?read(file).toString().trim().split('\n').map(JSON.parse):[];
for(const r of prev)if(r.type==='open')assert.equal(r.source,hash(read('qualify.mjs')));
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
const bytes=8*(H+W)*4;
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
let passes=0;
async function extract(rows,sites,calibrate=false){
  const bank=Object.fromEntries(sites.map(l=>[l,[]]));
  for(const row of rows){
    const n=session.advanced.tokenizePrompt(row.messages,{useChatTemplate:true}).length;
    const pos=[0,row.mid];
    if(calibrate)pos.push(row.positions[2][0]);
    wanted=pos.map(j=>n-1+j);
    const r=await score(row,true);
    passes++;
    assert.equal(n,r.promptTokenCount);
    assert(row.mid>0&&row.mid<r.tokenCount-1);
    if(calibrate)assert.deepEqual(row.positions.map(x=>x[1]),pos.map(j=>r.targetTokenIds[j]));
    for(const l of sites){
      const vs=new Float32Array(await snapshot(keyBuffers[l]));
      for(const [i,j] of pos.entries()){
        assert(coverage[l][wanted[i]]);
        const a=embedding(r.targetTokenIds[j]),b=embedding(row.ids[i]);
        const u=normalized(a.map((x,k)=>((x-b[k])*gamma[k]*(1+conv[l][k*4+3]))/Math.sqrt(5)));
        const v=normalized(vs.subarray(i*W,(i+1)*W));
        bank[l].push([u,v]);
      }
    }
  }
  return bank;
}
async function compileTask(task){
  const b=tick(),p0=passes,rows=support[task];
  const bank=await extract(rows,layers,true);
  const gains=layers.map(l=>0.25/(Math.SQRT2*frobenius(bank[l])));
  const packet=encode(pin,22,rows.map(r=>({...r,ids:r.ids.slice(0,2)})),gains);
  const d=decode(pin,packet);
  for(const [i,r] of d.rows.entries()){
    assert.deepEqual(r.messages,rows[i].messages);
    assert.equal(r.target,rows[i].target);
  }
  assert(packet.length<460);
  const old=prev.find(r=>r.type==='packet'&&r.task===task);
  if(old)assert.equal(old.hex,packet.toString('hex'));
  log({type:'packet',task,ms:tick()-b,passes:passes-p0,bytes:packet.length,hex:packet.toString('hex')});
  return packet;
}
async function expand(packet,sites){
  const {rows,gains,layers:ls}=decode(pin,packet);
  assert.deepEqual(ls,layers);
  const bank=await extract(rows,sites);
  const cache={};
  for(const l of sites){
    const buf=new Float32Array(bytes/4);
    for(const [j,[u,v]] of bank[l].entries()){
      buf.set(u,j*(W+H));buf.set(v,j*(W+H)+H);
    }
    cache[l]={buf:op.storage(buf),gain:gains[ls.indexOf(l)],sha:stamp(buf)};
  }
  return cache;
}
function release(c){for(const f of Object.values(c))f.buf.destroy()}
async function move(task,cache,order,sign,path){
  const t=tick();
  for(const l of order)await preflight(l,cache[l].buf,cache[l].gain,sign);
  for(const l of order)await write(l,cache[l].buf,cache[l].gain,sign);
  guard();
  const ms=tick()-t;
  const hashes=await digest();
  log({type:'move',task,path,order,sign,factors:order.map(l=>cache[l].sha),ms,verifiedMs:tick()-t,hashes});
  return hashes;
}
async function generate(task,arm){
  for(const p of [...requests.filter(p=>p.task===task||p.task==='retention'),leakage]){
    if(prev.some(r=>r.type==='answer'&&r.task===task&&r.arm===arm&&r.id===p.id))continue;
    const a=await gen(p);
    log({type:'answer',task,arm,id:p.id,...a});
  }
}
for(const task of tasks){
  if(prev.some(r=>r.type==='complete'&&r.task===task))continue;
  await generate(task,'base');
  const packet=await compileTask(task);
  const begin=tick(),p0=passes;
  const cache=await expand(packet,layers);
  const on=await move(task,cache,[23,22],1,'cold-on');
  assert(on.every((s,i)=>s.q!==base[i].q && s.gpu!==base[i].gpu));
  log({type:'switch',task,path:'cold-on',ms:tick()-begin,passes:passes-p0});
  for(let i=0;i<3;i++){
    assert.deepEqual(await move(task,cache,[22,23],-1,'resident-off'),base);
    assert.deepEqual(await move(task,cache,[23,22],1,'resident-on'),on);
  }
  release(cache);
  await generate(task,'edit');
  const undo=tick(),p1=passes;
  for(const l of layers){
    const temp=await expand(packet,[l]);
    const after=await move(task,temp,[l],-1,'cold-off');
    release(temp);
    assert.deepEqual(after[l-22],base[l-22]);
    if(l===23)assert.deepEqual(after,base);
  }
  log({type:'switch',task,path:'cold-off',ms:tick()-undo,passes:passes-p1});
  const p=requests.find(p=>p.task===task),r=await gen(p);
  const prior=read(file).toString().split('\n').filter(Boolean).map(JSON.parse).find(a=>a.type==='answer'&&a.task===task&&a.arm==='base'&&a.id===p.id);
  assert.equal(r.text,prior.text);
  log({type:'complete',task,reset:p.id,text:r.text,hashes:await digest(),peakKiB:process.resourceUsage().maxRSS});
}
for(const l of layers){state[l].codes.destroy();state[l].scales.destroy();keyBuffers[l].destroy()}
op.close();guard();log({type:'done',end:check()});
