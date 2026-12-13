const {encode}=await import('./contrast.mjs');
const {fit,dev:queries}=JSON.parse(read('inputs.json'));
const begin=tick(),labels={},pairedKeys=[[],[]];
for(const item of fit){
  const messages=item.messages;
  const n=session.advanced.tokenizePrompt(messages,{useChatTemplate:true}).length;
  wanted=[n-1];
  const r=await score({messages,target:item.label},true);
  assert.equal(n,r.promptTokenCount);assert.equal(r.tokenCount,1);
  labels[item.label]=r.targetTokenIds[0];
  for(const l of layers){
    assert(coverage[l][n-1]);
    pairedKeys[l-22].push(normalized(new Float32Array(await snapshot(keyBuffers[l])).slice(0,W)));
  }
}
const {packet,diagnostics}=encode(pairedKeys,fit,pin,labels);
log({type:'fit',ms:tick()-begin,labels,diagnostics,hex:packet.toString('hex')});
assert.deepEqual(await digest(),base);
const edited=await move(packet,1,'decision');
assert.notDeepEqual(edited,base);
for(const q of queries){
  const a=await gen({messages:q.messages});
  assert(a.promptTokens+64<=512);
  log({type:'answer',arm:'contrast',id:q.id,...a});
}
assert.deepEqual(await move(packet,-1,'base'),base);
log({type:'reset',id:queries[0].id,...await gen({messages:queries[0].messages})});
stop();
}finally{await session?.close();await gpu.close()}
