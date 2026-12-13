const p=read('lift.bin');
assert(unpack(p,pin).kind===1);
const prompts=read('blind-input.jsonl').toString().trim().split('\n').map(JSON.parse);
assert(prompts.length===24 && prompts.every(r=>!('expected' in r)));
const prev=process.env.PREV?read(process.env.PREV).toString().split('\n').filter(Boolean).map(JSON.parse):[];
for(const r of prev)if(r.type==='open')assert.equal(r.source,hash(read('blind.mjs')));
let first=prev.find(r=>r.type==='answer'&&r.arm==='base'&&r.id===prompts[0].id);
for(const arm of ['base','lift']){
  if(arm==='lift'){
    const on=await move(p,1,'active');
    assert.equal(hash(JSON.stringify(on)),read('lift.sha').toString().trim());
  }
  for(const row of prompts){
    if(prev.some(r=>r.type==='answer'&&r.id===row.id&&r.arm===arm))continue;
    const a=await gen(row);
    if(!first)first=a;
    log({type:'answer',id:row.id,arm,...a});
  }
}
assert.deepEqual(await move(p,-1,'clear'),base);
const after=await gen(prompts[0]);
assert.equal(after.text,first.text);
log({type:'reset',...after});
stop();
