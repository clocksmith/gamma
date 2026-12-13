const {fit,dev:queries}=JSON.parse(read('inputs.json'));
const prior=process.env.PREV?read(process.env.PREV).toString().split('\n').filter(Boolean).map(JSON.parse):[];
for(const r of prior){
  if(r.type==='open')assert.equal(r.source,hash(read('qualify.mjs')));
  if(r.type==='setup')assert.deepEqual(r.base,base);
}
for(const [i,q] of queries.entries()){
  for(const arm of i%2===0?['base','examples']:['examples','base']){
    if(prior.some(r=>r.type==='answer'&&r.id===q.id&&r.arm===arm))continue;
    const messages=arm==='base'?q.messages:[q.messages[0],...fit.flatMap(s=>[s.messages[1],
      {role:'assistant',content:s.label}]),q.messages[1]];
    const a=await gen({messages});assert(a.promptTokens+64<=512);
    log({type:'answer',arm,id:q.id,...a});
  }
}
assert.deepEqual(await digest(),base);
stop();
}finally{await session?.close();await gpu.close()}
