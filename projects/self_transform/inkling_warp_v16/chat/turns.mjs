// Commit human-visible answers to the ordinary thread only after the scheduler succeeds.
// Decisions for each explicit selection use one independently authorized job at a time.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {resident} from './session.mjs';
import {key} from './rivals.mjs';
import {jobs} from './jobs.mjs';
const now=()=>performance.now();
const owner='local-owner';

export async function run({identity,pack,reset,restore,push,choose,cache,archive,signature,
                           log,mem,stats,probe,activity,shelf}){
  const {chat,role,cases,turns,approval}=pack;
  const n=Object.keys(approval).length;
  assert(n===(pack.mode==='smoke'?2:20)&&cases.length===2*n&&turns.length===n*3/2);
  const app=jobs({model:identity.slice('sha256:'.length),owner,pack,archive,reset,restore,push,choose,stats,
    fetchLesson:j=>readFileSync(new URL('./skills/'+j+'.local',import.meta.url)),
    log:(event,row)=>log(event,{...row,...mem()})});
  for(const [j,pin]of Object.entries(approval))app.grant(j,pin);
  let start=now();
  await reset();await push(chat);
  const root=await cache(chat,['job','chat']);
  let visible=root;
  log('root',{n:chat.length,ms:now()-start,history:root.snap.signature,ticket:root.ticket,
    bytes:root.snap.size,...stats(chat.length),...mem()});
  const initial=await probe(0,null,'chat',root,'old');
  const segments=[];
  let active;
  const session=await resident({identity,reset,log,done:reset,
    async bind(ids){assert.deepEqual(ids,[]);},
    async run(req,{signal}){
      const {i,action}=req.context;
      const q=turns[i];
      assert.equal(req.messages[0].content,q.text);
      assert.equal(req.threadId,'current-work');
      assert.equal(req.context.revision,visible.snap.signature);
      const indices=q.indices.filter((_,j)=>!(action==='survivor'&&j===req.context.skip));
      const items=indices.map(v=>cases[v]);
      return app.answer(req.participantId,items,signal,(index,field)=>{
        if(action==='cancel'&&index===1){
          log('interrupted',{i,first:field.hash,revision:visible.snap.signature});
          active.abort(new Error('Stop after one decision on second job'));
        }
      });
    }});
  async function query(i,action,skip=-1){
    const who=new AbortController();
    assert(!active);active=who;
    try{
      return await session.submit({threadId:'current-work',text:turns[i].text,
        context:{i,action,skip,revision:visible.snap.signature},controller:who,maxOutputTokens:4});
    }finally{active=null;}
  }
  async function inspect(item,phase){
    const result=await probe(0,null,'chat',item,phase);
    const more=[];
    for(const q of pack.later){
      await restore(item);
      more.push(await choose(q.ids,q.options));stats(q.ids.length);
    }
    log('recent',{phase,report:more});
    return {result,more};
  }
  async function challenge(i){
    const t=now(),saved=visible.snap.signature;
    const original=await inspect(visible,'pre-'+i);
    await assert.rejects(query(i,'cancel'),/Stop after one decision/);
    await restore(visible,true);
    assert.equal(saved,visible.snap.signature);
    assert.deepEqual(await inspect(visible,'post-'+i),original);
    const a=now(),both=await query(i,'preview');
    const skip=Number(i!==n),j=both[skip].job;
    const b=now();
    assert(app.remove(j));
    const labels=turns[i].indices.map(v=>cases[v]);
    // A disabled job must fail before any access. No inference on this attempted call.
    await assert.rejects(app.answer(owner,labels,new AbortController().signal),/Job unavailable/);
    const gone=now(),alone=await query(i,'survivor',skip);
    assert.deepEqual(alone,[both[1-skip]]);
    await restore(visible,true);
    const x=now();
    app.grant(j,approval[j]);
    const reloaded=await query(i,'reload');
    assert.deepEqual(reloaded,both);
    await restore(visible,true);
    log('challenge',{i,skip,removed:j,prior:saved,preview:key(both),remaining:key(alone),reloaded:key(reloaded),
      cancellationAndProbes:a-t,previewMs:b-a,disableAndTest:gone-b,aloneMs:x-gone,reloadMs:now()-x,ms:now()-t,
      ...mem()});
    return both;
  }
  try{
    for(const [i,q] of turns.entries()){
      const expected=i===n||i===turns.length-1?await challenge(i):null;
      const t=now(),before=activity();
      const prior=visible;
      const answers=await query(i,'accept');
      if(expected)assert.deepEqual(answers,expected);
      const proposal=now();
      const bits=answers.map(x=>x.fields.map(y=>y.chosen).join('')).join('');
      assert(q.answers[bits]);
      const ids=q.request.concat(q.answers[bits]);
      // No job prefix, example tokens, or hidden state ever enter the visible thread.
      await restore(prior);
      const q0=now();await push(ids);const q1=now();
      const updated=await cache(prior.ids.concat(ids),['visible',String(i)]);
      try{
        assert.equal(updated.snap.signature,await signature());
      }catch(e){updated.snap.destroy();throw e;}
      if(prior!==root)prior.snap.destroy();
      visible=updated;
      segments.push({ids,expected:visible.snap.signature});
      const s=shelf();
      log('accepted',{i,prior:prior.snap.signature,history:visible.snap.signature,transcript:key(visible.ids),
        appended:key(ids),n:ids.length,length:visible.ids.length,bits,jobs:answers.map(a=>a.job),answer:key(answers),
        ask:proposal-t,restore:q0-proposal,append:q1-q0,check:now()-q1,ms:now()-t,
        before,after:activity(),jobsBytes:app.bytes(),pages:s.retained,peaks:s.peaks,...stats(ids.length),...mem()});
    }
    const t=now();
    const before=await inspect(visible,'with-jobs');
    app.close();
    await restore(visible,true);
    assert.deepEqual(await inspect(visible,'without-jobs'),before);
    log('removed',{ms:now()-t,history:visible.snap.signature,jobBytes:app.bytes(),...mem()});
    const begin=now();
    // Fresh state, one uninterrupted forward replay of exactly the visible tokens, same token blocks.
    await reset();await push(chat);
    assert.equal(await signature(),root.snap.signature);
    let total=chat.length;
    for(const [i,segment] of segments.entries()){
      await push(segment.ids);
      total+=segment.ids.length;
      const digest=await signature();
      assert.equal(digest,segment.expected);
      log('replay',{i,length:total,history:digest});
    }
    const clean=await archive(visible.ids,['visible','clean']);
    try{
      assert.equal(clean.snap.signature,visible.snap.signature);
      assert.deepEqual(await inspect(clean,'clean'),before);
      log('reconstructed',{history:clean.snap.signature,bytes:clean.snap.size,ms:now()-begin,...mem()});
    }finally{clean.snap.destroy();}
    start=now();
    await restore(root,true);
    assert.deepEqual(await probe(0,null,'chat',root,'restored'),initial);
    log('restored',{history:root.snap.signature,ms:now()-start,...mem()});
  }finally{
    await session.close();
    if(visible!==root)visible.snap.destroy();
    root.snap.destroy();
    const storage=shelf();
    assert.equal(storage.retained.bufferBytes,0);
    log('released',{...storage,...mem()});
  }
}
