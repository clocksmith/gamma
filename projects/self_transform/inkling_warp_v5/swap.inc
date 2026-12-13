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
