// Observe the exact same cached reviewer, keeping learned judgments out of its history.
import {appendFileSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {resident} from './session.mjs';
import {key,hashOrder,sha} from './rivals.mjs';
import {BYTES} from './states.mjs';
const now=()=>performance.now();

export async function run({identity,pack,deviceReader,out,reset,restore,push,choose,cache,
                           log,mem,stats,probe,activity}){
  const {mode,chat,prefix,cases,grammar}=pack;
  const path=join(out,'samples.f32');
  assert(!existsSync(path)&&chat.length===3000&&prefix.length===1072);
  let count=0;
  async function remember(ids,name,from){
    const t=now();
    if(from)await restore(from);
    else await reset();
    await push(ids);
    const trace=stats(ids.length);
    const item=await cache([...(from?.ids??[]),...ids],['private',name]);
    log('saved',{name,ms:now()-t,bytes:item.snap.size,ticket:item.ticket,
      history:item.snap.signature,n:ids.length,...trace,...mem()});
    return item;
  }
  const base=await remember(chat,'chat');
  const original=await probe(0,null,'chat',base,'old');
  const role=await remember(prefix,'fixed',base);
  const session=await resident({identity,log,reset,done:reset,
    async bind(list){assert.deepEqual(list,[]);},
    async run(req){
      const {rank,i,repeat}=req.context;
      const q=cases[i],before=activity(),a=now();
      assert.equal(q.text,req.messages[0].content);
      await restore(role);
      const loaded=now(),fields=[],samples=[],spans=[];
      let n=0;
      for(const [j,parts] of grammar.parts.entries()){
        const ids=(j?[grammar.tokens[fields[j-1].chosen]]:q.ids).concat(parts);
        n+=ids.length;
        deviceReader.arm(role.ids.length+n);
        const field=await choose(ids,['0','1']),s=now();
        const observed=await deviceReader.finish();
        const t=now();
        assert.equal(observed.length,BYTES);
        fields.push(field);samples.push(observed);
        spans.push({ms:t-a,copy:t-s,n});
      }
      const data=Buffer.concat(samples);
      const tag=sha(data),offset=count*BYTES*4;
      appendFileSync(path,data);
      count++;
      log('observedStates',{rank,i,repeat,entry:key(q),prefix:role.ticket,tag,offset,
        fields,spans,load:loaded-a,wall:now()-a,n,...stats(n),before,after:activity(),...mem()});
      return {tag,fields};
    }
  });
  try{
    const order=hashOrder(cases.length,[16171,mode]);
    const submit=(i,rank,repeat=false)=>session.submit({threadId:'draft-states',
      text:cases[i].text,context:{i,rank,repeat},maxOutputTokens:4});
    let first;
    for(const [rank,i] of order.entries()){
      const result=await submit(i,rank);
      if(!rank)first=result;
    }
    assert.deepEqual(await submit(order[0],0,true),first);
    assert.equal(count,cases.length+1);
    const t=now();
    await restore(base,true);
    assert.deepEqual(await probe(0,null,'chat',base,'restored'),original);
    log('restored',{history:base.snap.signature,count,ms:now()-t,...mem()});
  }finally{
    await session.close();base.snap.destroy();role.snap.destroy();
  }
}
