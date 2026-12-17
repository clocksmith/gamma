// Open development. A private preview is discarded, never sent.
import {appendFileSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {resident} from './session.mjs';
import {key,hashOrder,sha} from './rivals.mjs';
import {retrieval} from './retrieve.mjs';
import {BYTES} from './states.mjs';

const time=()=>performance.now();

export async function run({identity,pack,deviceReader,out,reset,restore,push,choose,cache,
  log,mem,stats,probe,activity}){
  const {mode,chat,roles,cases,demos,grammar}=pack;
  const prompts=mode==='review';
  const names=prompts?['plain','fixed','retrieve','suffix']:['read'];
  const path=join(out,'samples.f32');
  assert(!existsSync(path));
  let count=0;
  const snapshots={};
  const t=time(),select=prompts?retrieval(demos):null;
  log('index',{ms:time()-t,len:demos.length,mode});
  async function save(name,ids,base){
    const before=activity(),t=time();
    if(!base)await reset();else await restore(base);
    const s=time();await push(ids);
    const pref=time(),trace=stats(ids.length);
    const item=await cache([...(base?.ids??[]),...ids],['private',name]);
    snapshots[name]=item;
    log('memo',{name,n:ids.length,length:item.snap.n,history:item.snap.history,
      bytes:item.snap.size,ticket:item.ticket,signature:item.snap.signature,
      restore:s-t,prefill:pref-s,snapshot:time()-pref,...trace,before,after:activity(),...mem()});
    return item;
  }
  const base=await save('chat',chat);
  const original=await probe(0,null,'chat',base,'old');
  if(prompts){
    await save('plain',roles.plain,base);
    await save('fixed',roles.fixed,base);
    assert.deepEqual(roles.plain,roles.retrieve);
  }
  const session=await resident({identity,log,reset,done:reset,
    async bind(list){assert.deepEqual(list,[]);},
    async run(req){
      const {arm,i,rank,repeat}=req.context;
      const q=cases[i];
      assert.equal(q.text,req.messages[0].content);
      const sample=arm==='suffix'||arm==='read';
      const item=sample?base:snapshots[arm==='retrieve'?'plain':arm];
      const before=activity(),start=time();
      await restore(item);
      const loaded=time(),chosen=arm==='retrieve'?select(q.text):arm==='fixed'?pack.fixed:[];
      const demos=arm==='retrieve'?chosen.flatMap(j=>pack.demos[j].ids):[];
      const formatted=time();
      let at=0,h=null,read=0,copy=0,record=0,offset=null;
      if(sample){
        deviceReader.arm(item.ids.length+q.ids.length);
        await push(q.ids);
        const sampled=time(),bytes=await deviceReader.finish();
        const host=time();
        assert.equal(bytes.length,BYTES);
        h=sha(bytes);offset=count++*BYTES;
        appendFileSync(path,bytes);
        read=sampled-formatted;copy=host-sampled;record=time()-host;
      }
      const fields=[];
      let added=0;
      if(prompts){
        for(const [k,parts] of grammar.parts.entries()){
          const input=k?[grammar.tokens[fields.at(-1).chosen]]:sample?pack.suffix:[...demos,...q.ids];
          const ids=[...input,...parts];
          added+=ids.length;
          fields.push(await choose(ids,['0','1']));
          if(!k)at=time()-start;
        }
      }
      const n=(sample?q.ids.length:0)+added, wall=time()-start;
      const result={fields,h};
      log('review',{arm,i,rank,repeat,entry:key(q),prefix:item.ticket,chosen,read,copy,record,
        offset,...result,n,first:at,wall,load:loaded-start,retrieve:formatted-loaded,...stats(n),
        before,after:activity(),...mem()});
      return result;
    }
  });
  try{
    const order=hashOrder(cases.length,[16031,mode]);
    const submit=(i,arm,rank,repeat=false)=>session.submit({threadId:'private-review',
      text:cases[i].text,context:{i,rank,arm,repeat},maxOutputTokens:4});
    const first={};
    for(const [rank,i] of order.entries()){
      for(const j of hashOrder(names.length,[16032,mode,rank])){
        const arm=names[j];
        const answer=await submit(i,arm,rank);
        if(!rank)first[arm]=answer;
      }
    }
    for(const arm of names){
      const check=await submit(order[0],arm,0,true);
      assert.deepEqual(check,first[arm]);
    }
    assert.equal(count,cases.length+1);
    const t=time();
    await restore(base,true);
    const restored=time();
    assert.deepEqual(await probe(0,null,'chat',base,'restored'),original);
    log('restored',{history:base.snap.signature,restoreAndVerify:restored-t,probes:time()-restored,
      samples:count,bytes:count*BYTES,...mem()});
  }finally{
    await session.close();
    for(const item of Object.values(snapshots))item.snap.destroy();
  }
}
