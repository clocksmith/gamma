const {compile}=await import('./decision-codec.mjs');
const {fit,dev:queries}=JSON.parse(read('decision.json'));
const prior=process.env.PREV?read(process.env.PREV).toString().split('\n').filter(Boolean).map(JSON.parse):[];
for(const r of prior)if(r.type==='open')assert.equal(r.source,hash(read('decision.mjs')));
const startFit=tick(),labels={},contrasts=[[],[]];
for(const item of fit){
  const messages=item.decision;
  const n=session.advanced.tokenizePrompt(messages,{useChatTemplate:true}).length;
  wanted=[n-1];
  const r=await score({messages,target:item.label},true);
  assert.equal(n,r.promptTokenCount);assert.equal(r.tokenCount,1);
  labels[item.label]=r.targetTokenIds[0];
  for(const l of layers){
    assert(coverage[l][n-1]);
    const v=normalized(new Float32Array(await snapshot(keyBuffers[l])).slice(0,W));
    contrasts[l-22].push(item.label==='NO'?v:v.map(x=>-x));
  }
}
const {packet:A,stats}=compile(contrasts,pin,1,labels.NO,labels.YES);
const B=read('lift.bin');
const hex=A.toString('hex');
for(const r of prior)if(r.type==='fit')assert.equal(r.hex,hex);
log({type:'fit',ms:tick()-startFit,stats,hex,labels});
function examples(item){
  return [item.decision[0],...fit.flatMap(s=>[s.decision[1],{role:'assistant',content:s.label}]),item.decision[1]];
}
async function emit(item,arm,messages){
  if(prior.some(r=>r.type==='answer'&&r.id===item.id&&r.arm===arm))return;
  const a=await gen({messages});assert(a.promptTokens+64<=512);
  log({type:'answer',arm,id:item.id,...a});
}
for(const item of queries){
  await emit(item,'base',item.decision);
  await emit(item,'base-joint',item.joint);
}
for(const item of queries)await emit(item,'examples',examples(item));
const onlyA=await move(A,1,'A');
for(const item of queries)await emit(item,'classifier',item.decision);
assert.deepEqual(await move(A,-1,'base'),base);
const onlyB=await move(B,1,'B');
assert.equal(hash(JSON.stringify(onlyB)),read('lift.sha').toString().trim());
for(const item of queries)await emit(item,'serializer',item.serialize);
const together=await move(A,1,'BA');
for(const item of queries){
  await emit(item,'stack',item.decision);
  await emit(item,'stack-joint',item.joint);
}
assert.deepEqual(await move(A,-1,'B'),onlyB);
assert.deepEqual(await move(B,-1,'base'),base);
assert.deepEqual(await move(A,1,'A'),onlyA);
assert.deepEqual(await move(A,-1,'base'),base);
assert.deepEqual(await move(B,1,'B'),onlyB);
assert.deepEqual(await move(A,1,'BA'),together);
assert.deepEqual(await move(A,-1,'B'),onlyB);
assert.deepEqual(await move(B,-1,'base'),base);
const checkAnswer=await gen({messages:queries[0].decision});
const originalAnswer=[...prior,...read(file).toString().trim().split('\n').map(JSON.parse)].find(r=>r.type==='answer'&&r.arm==='base'&&r.id===0);
assert.equal(checkAnswer.text,originalAnswer.text);
log({type:'reset',...checkAnswer});stop();
