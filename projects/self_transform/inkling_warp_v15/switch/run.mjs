// Reploid local-only session. Model completions are never executed or sent to a peer.
import assert from 'node:assert/strict';
import {resident} from './session.mjs';
import {hashOrder,retrieve,key} from './rivals.mjs';

const now=()=>performance.now();
const owner='local-owner', threadId='workbench';
const stop=200010;
export const modes=['plain','shots','retrieve','write','repeat','find','middle','passes','both','layers','static'];
const kinds=['search','code'];

export async function play({pack,log,identity,board,reset,restore,cache,probe,push,rank,stats,mem,digest,activity}) {
  const rootName=[owner,threadId,identity,'root'];
  const start=now();
  await reset();await push(pack.chat);
  const built=now();
  const root=await cache(pack.chat,rootName);
  log('context',{n:root.ids.length,bytes:root.snap.size,meta:root.snap.meta,kv:root.snap.history,
    prefill:built-start,save:now()-built,signature:root.snap.signature,...stats(root.ids.length),...mem()});
  assert.equal(root.ids.length,3000);
  const bad=root.ids.slice();bad[0]++;
  assert.throws(()=>root.snap.check(bad,root.ticket));
  assert.throws(()=>root.snap.check(root.ids,'1'.repeat(64)));
  const initial=await probe(0,null,'chat',root,'old');
  let branch=null,controller;
  const closeBranch=()=>{branch?.snap.destroy();branch=null;};
  const session=await resident({identity,reset,log,bind:board.bind,done:board.clear,
    async run(req,{signal}){
      const {kind,i,mode,phase,ordinal}=req.context;
      assert.equal(req.participantId,owner);assert.equal(req.threadId,threadId);
      const q=pack.cases[i][kind],adapters=board.adapters(mode);
      assert.deepEqual(req.model.adapters,adapters);
      assert.equal(req.messages[0].content,q.text);
      const before=activity(),t0=now();
      const profile=pack.profiles[kind];
      const label=key([rootName,root.ticket,kind,mode,adapters]);
      const fixed=mode==='shots'?profile.fixed:[];
      const prefix=[...profile.role,...fixed.flatMap(k=>profile.demo[k].ids)];
      if(!branch){
        await restore(root);
        board.begin(adapters);
        const pre=now();
        await push(prefix);
        const done=now();
        const activations=board.usage(prefix.length);
        const snap=await cache([...root.ids,...prefix],label);
        branch={...snap,label};
        log('branch',{mode,kind,phase,ordinal,load:pre-t0,process:done-pre,save:now()-done,
          bytes:snap.snap.size,meta:snap.snap.meta,signature:snap.snap.signature,
          n:prefix.length,...stats(prefix.length),...activations,...mem()});
      }
      assert.equal(branch.label,label);
      assert.deepEqual(branch.ids,[...root.ids,...prefix]);
      await restore(branch);
      board.begin(adapters);
      const ready=now();
      const pick=mode==='retrieve'?retrieve(profile.demo,q.text):[];
      const extra=pick.flatMap(k=>profile.demo[k].ids);
      const input=[...extra,...q.ids];
      let ids=[],hashes=[],first;
      let next=input;
      for(let n=0;n<req.maxOutputTokens;n++){
        signal.throwIfAborted();
        const r=await rank(next,kind==='search'?[32,33,34,35,36]:null);
        if(!n)first=now();
        ids.push(r.id);hashes.push(r.hash);
        if(phase==='cancel'){
          log('interrupt',{...req.context,first:r.hash,n:input.length,...board.usage(input.length)});
          controller.abort();
          signal.throwIfAborted();
        }
        if(kind==='search'||r.id===stop)break;
        next=[r.id];
      }
      const done=now();
      const n=input.length+ids.length-1;
      const used=board.usage(n);
      log('output',{...req.context,tokens:ids,logits:key(hashes),firstHash:hashes[0],n,...used,...stats(n),
        prefix:prefix.length,extra:extra.length,selected:pick.length?pick:fixed,prepare:ready-t0,
        first:first-t0,decode:done-first,wall:done-t0,before,after:activity(),...mem()});
      return {ids,logits:key(hashes),firstHash:hashes[0]};
    }});
  async function call(mode,kind,i,phase,ordinal=0){
    const q=pack.cases[i][kind];
    controller=new AbortController();
    try{
      return await session.submit({threadId,controller,text:q.text,context:{mode,kind,i,phase,ordinal},
        adapters:board.adapters(mode),maxOutputTokens:kind==='search'?1:96});
    }finally{
      assert(board.empty());
    }
  }
  const resetProof=async tag=>{
    assert(board.empty());
    await restore(root,true);
    assert.deepEqual(await probe(0,null,'chat',root,tag),initial);
    log('clean',{tag,signature:root.snap.signature});
  };
  const one=async(mode,kind,i,phase,ordinal)=>{
    try{return await call(mode,kind,i,phase,ordinal);}
    finally{closeBranch();}
  };
  try{
    // One continuous session, same public transcript. These previews never commit.
    const baseline=await one('plain','search',0,'initial');
    const remaining=await one('middle','search',0,'initial');
    const write=await one('write','code',0,'initial');
    const mixed=await one('passes','code',0,'together');
    const kept=await one('middle','search',0,'remove-write');
    assert.deepEqual(kept,remaining);
    await one('passes','search',0,'together');
    assert.deepEqual(await one('write','code',0,'remove-middle'),write);
    await assert.rejects(one('passes','code',0,'cancel'),{name:'AbortError'});
    assert.deepEqual(await one('plain','search',0,'restored'),baseline);
    await resetProof('cancel');
    log('isolation',{write:write.logits,middle:kept.logits,base:baseline.logits,combined:mixed.logits});

    // Pair the same requests under each policy. One root plus at most one branch.
    const all=modes.flatMap(mode=>kinds.map(kind=>[mode,kind]));
    let committed;
    for(const ordinal of hashOrder(all.length,[16091])){
      const [mode,kind]=all[ordinal];
      const indices=hashOrder(pack.cases.length,[16092,kind]);
      for(const i of indices){
        const result=await call(mode,kind,i,'compare',ordinal);
        if(!i && kind==='code' && mode==='passes')assert.deepEqual(result,mixed);
        if(!i && kind==='search' && mode==='find')committed=result;
      }
      closeBranch();
      await restore(root,true);
      log('return',{mode,kind,ordinal,signature:root.snap.signature});
    }
    // Commit one public question and its actual reply after dropping private instructions.
    // Never put the temporary branch's K/V or convolution state in the public transaction.
    const tail=[...pack.cases[0].search.ids,...committed.ids,stop];
    const t=now();
    await restore(root);
    const load=now();
    await push(tail);
    const end=now(), usage=stats(tail.length);
    const ids=[...root.ids,...tail];
    const published=await cache(ids,[...rootName,'public',key(tail)]);
    const saved=now();
    try{
      await restore(root,true);await push(tail);
      const check=await digest(ids.length);
      assert.equal(check,published.snap.signature);
      const verified=now();
      log('public',{signature:check,n:tail.length,total:ids.length,restore:load-t,repair:end-load,
        save:saved-end,verify:verified-saved,bytes:published.snap.size,meta:published.snap.meta,...usage,...mem()});
      await probe(0,null,'chat',published,'committed');
    }finally{published.snap.destroy();}
    await resetProof('restore');
  }finally{
    closeBranch();root.snap.destroy();await session.close();
  }
}
