const controls=read('prompts.jsonl').toString().trim().split('\n').map(JSON.parse).filter(x=>x.task==='retention');
assert.equal(controls.length,8);
const collisions=queries.slice(0,2).map(r=>({id:'reverse-'+r.id,messages:substitute(r.messages)}));
async function emit(arm,q){
  const answer=await gen(q);log({type:'answer',arm,id:q.id,...answer});
}
for(const q of queries)await emit('rewrite',{...q,messages:substitute(q.messages)});
for(const q of controls)await emit('control',q);
await apply(packet,false);
for(const q of queries)await emit('swap',q);
for(const q of collisions)await emit('reverse',q);
for(const q of controls)await emit('retained',q);
await apply(packet,true);
assert.deepEqual(await digest(),base);
await emit('reset',queries[0]);
stop();
}finally{await session?.close();await gpu.close()}
