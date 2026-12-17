// A user's explicit selection of self-contained work. All evidence for each question
// is either in the approved lesson or in the selected text. No tool authority.
import assert from 'node:assert/strict';
import {decode, moves, sha} from './lesson.mjs';

const tick = () => performance.now();
const own = (table, j) => typeof j === 'string' && /^j[0-9]{2}$/.test(j) && Object.hasOwn(table,j);

export function jobs({model, owner, pack, fetchLesson, archive, reset, restore, push, choose, stats, log}){
  const {grammar,role,headers,profile}=pack;
  const {tokens,parts}=grammar;
  const live=new Map();
  const allow=new Map();
  let busy=false,closed=false;
  function idle(){assert(!closed&&!busy);}
  function grant(j,digest){
    idle();
    assert(own(pack.jobs,j)&&own(headers,j)&&/^[0-9a-f]{64}$/.test(digest));
    assert(!allow.has(j)&&!live.has(j));
    allow.set(j,digest);
  }
  function remove(j){
    idle();
    assert(allow.delete(j));
    const item=live.get(j);
    if(item){item.snap.destroy();live.delete(j);}
    return Boolean(item);
  }
  function bytes(){
    let n=0;
    for(const {snap} of live.values())n+=snap.size+snap.meta;
    return n;
  }
  async function activate(j,signal){
    const digest=allow.get(j);
    assert(digest);
    if(live.has(j))return live.get(j);
    const t=tick();
    const data=await fetchLesson(j);
    signal.throwIfAborted();
    const id={model,profile,job:pack.jobs[j],header:headers[j]};
    const records=decode(id,data,digest);
    const ids=role.concat(moves(id,records,grammar).flatMap(r=>r.ask.concat(r.answer)));
    assert(ids.length>0&&ids.length<=7900);
    const read=tick();
    await reset();
    await push(ids);
    const loaded=tick(),trace=stats(ids.length);
    const saved=await archive(ids,['local',owner,j,digest]);
    try{
      signal.throwIfAborted();
      await restore(saved,true);
      signal.throwIfAborted();
    }catch(e){saved.snap.destroy();throw e;}
    live.set(j,saved);
    log('active',{job:j,n:ids.length,digest:sha(data),sourceBytes:data.length,examples:records.length,
      bytes:saved.snap.size,meta:saved.snap.meta,host:bytes(),ticket:saved.ticket,history:saved.snap.signature,
      read:read-t,prefill:loaded-read,saveAndCheck:tick()-loaded,ms:tick()-t,...trace});
    return saved;
  }
  async function answer(principal,items,signal,onFirst=()=>{}){
    idle();
    assert.equal(owner,principal);
    assert(Array.isArray(items)&&items.length>0&&items.length<=20);
    // Check the entire request before loading any card.
    for(const {job,message} of items){
      assert(allow.has(job),'Job unavailable');
      assert(Array.isArray(message)&&message.length>=4&&message.length<=128);
      assert(message[0]===200000&&message[1]===200004&&message.at(-1)===200010);
      assert(message.slice(2,-1).every(x=>Number.isInteger(x)&&x>=0&&x<200000));
    }
    const frozen=items.map(q=>({job:q.job,message:q.message.slice()}));
    busy=true;
    try{
      const results=[];
      for(const {job,message} of frozen){
        signal.throwIfAborted();
        const cold=!live.has(job);
        const current=await activate(job,signal);
        const start=tick();
        await restore(current);
        signal.throwIfAborted();
        const ready=tick(),a=message.concat(parts[0]);
        const first=await choose(a,['0','1']);
        onFirst(results.length,first);
        signal.throwIfAborted();
        const b=[tokens[first.chosen],...parts[1]];
        const second=await choose(b,['0','1']);
        signal.throwIfAborted();
        const n=a.length+b.length,trace=stats(n);
        const pair={job,fields:[first,second],prefix:current.ticket,routes:trace.routes};
        log('advice',{...pair,cold,n,load:ready-start,ms:tick()-start,...trace});
        results.push(pair);
      }
      return results;
    }finally{busy=false;}
  }
  function close(){
    idle();
    for(const j of Array.from(allow.keys()))remove(j);
    assert.equal(bytes(),0);
    closed=true;
  }
  return {grant,remove,answer,bytes,close};
}
