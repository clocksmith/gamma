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
