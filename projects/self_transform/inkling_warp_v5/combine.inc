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
