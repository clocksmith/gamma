// One trusted local transport. Item strings never select commands or grant access.
import assert from 'node:assert/strict';
import {randomBytes} from 'node:crypto';
import {lessonBook} from './book.mjs';
import {resident} from './session.mjs';
import {define,item,visible,object,check,Invalid,key,save,unpack} from './spec.mjs';

const actor='local-owner';
const now=()=>performance.now();
const brief=({examples,approval,bytes,history,canUndo,canRedo})=>
  ({examples,approval,bytes,history,canUndo,canRedo});

export async function serve(io,frames,send){
  const {identity,pack,shelf,deviceReader,reset,restore,cache,choose,push,log,
    mem,stats,encode,probe,signature}=io;
  const {chat,grammar,role}=pack;
  const model=identity.slice(7);
  // The boot package has no queue, labels, job descriptions or skills.
  assert.deepEqual(Object.keys(pack).sort(),['chat','grammar','mode','recall','role','tokenizer']);
  assert.deepEqual(Array.from(encode(' Yes')),[grammar.tokens['1']]);
  assert.deepEqual(Array.from(encode(' No')),[grammar.tokens['0']]);
  const began=now();
  await reset();await push(chat);
  const root=await cache(chat,['chat','start']);
  log('root',{n:chat.length,history:root.snap.signature,ms:now()-began,...stats(chat.length),...mem()});
  let current=root,commonLive=true;
  const original=await probe(0,null,'chat',root,'original');
  const t=now();
  await reset();await push(role);
  const common=await cache(role,['job','start']);
  log('role',{ms:now()-t,n:role.length,history:common.snap.signature,...stats(role.length),...mem()});
  const changes=[];
  const active=new Set();
  let titles,definition,book,pending,inflight,steps=0;
  const room=await resident({identity,log,reset,done:reset,bind:async jobs=>assert.deepEqual(jobs,[]),
    async run(request,{signal}){
      const {items,teach}=inflight;
      assert.equal(request.messages[0].content,items.map(x=>x.text).join('\n\n'));
      return book.ask(request.participantId,items,{teach,signal});
    }
  });

  async function query(r){
    object(r,['op','items'],['keep']);
    const teach=r.op==='teach',keep=r.keep===true;
    check(!Object.hasOwn(r,'keep')||(!teach&&typeof r.keep==='boolean'),'Only an advice request can update the chat.');
    check(Array.isArray(r.items)&&r.items.length>=1&&r.items.length<=2,'Ask one job or a pair.');
    const items=r.items.map(x=>item(encode,titles,x));
    check(new Set(items.map(x=>x.job)).size===items.length,'Use different jobs in a pair.');
    for(const q of items){
      check(active.has(q.job),'Job unavailable.');
      check(!teach||book.inspect(actor,q.job).examples<16,'Sixteen examples already stored.');
    }
    const context={sequence:steps,teach,jobs:items.length,keep};
    inflight={items,teach};
    let result;
    try{
      result=await room.submit({threadId:'personal',context,maxOutputTokens:4,
        text:items.map(x=>x.text).join('\n\n')});
    }finally{inflight=null;}
    assert.equal(Boolean(result.ticket),teach);
    const votes=result.results.map((row,k)=>{
      const {job,adjust}=items[k];
      assert.equal(job,row.job);
      const answer=adjust.map((on,f)=>(on?row.prediction:row.base)[f]).join('');
      return {job,answer,examples:row.base,corrected:row.prediction,
        version:row.version,evidence:key([row.outputs,row.samples,row.visits.routes])};
    });
    if(keep){
      const delta=visible(encode,items,votes.map(v=>v.answer));
      check(current.ids.length+delta.length<7900,'Conversation full. Ask again without keeping the reply.');
      await restore(current,true);
      await push(delta);
      const next=await cache(current.ids.concat(delta),['chat','accepted']);
      stats(delta.length);
      try{await restore(next,true);}catch(e){next.snap.destroy();throw e;}
      const previous=current;
      current=next;
      changes.push({delta,digest:next.snap.signature});
      if(previous!==root)previous.snap.destroy();
    }
    if(teach)pending={token:randomBytes(16).toString('hex'),internal:result.ticket,n:items.length};
    return {votes,ticket:pending?.token,kept:keep};
  }

  async function execute(r){
    check(r&&typeof r==='object'&&typeof r.op==='string');
    const op=r.op;
    if(op==='close'){object(r,['op']);return {closing:true};}
    if(!book){
      const result=define(r,pack,identity,encode);
      ({titles,definition}=result);
      book=lessonBook({owner:actor,model,...definition,common,restore,cache,choose,push,stats,deviceReader});
      for(const job of Object.keys(titles)){book.grant(actor,job);active.add(job);}
      return {jobs:[...active]};
    }
    if(pending){
      check(op==='confirm'||op==='cancel','Confirm or cancel the previous suggestion.');
      object(r,op==='confirm'?['op','ticket','answers']:['op','ticket']);
      check(pending.token===r.ticket,'Stale teaching ticket.');
      const {internal,n}=pending;
      if(op==='cancel'){
        book.decline(actor,internal);pending=null;
        return {cancelled:true};
      }
      check(Array.isArray(r.answers)&&r.answers.length===n&&
        r.answers.every(y=>typeof y==='string'&&/^[01]{2}$/.test(y)),'Give both decisions for each job.');
      const learned=await book.confirm(actor,internal,r.answers);
      pending=null;
      return {learned:learned.map(v=>({job:v.job,...brief(v)}))};
    }
    if(op==='ask'||op==='teach')return query(r);
    if(op==='status'){
      object(r,['op']);
      return {totals:book.totals(actor),jobs:[...active].map(job=>({job,...brief(book.inspect(actor,job))}))};
    }
    object(r,op==='load'?['op','job','approved','data']:['op','job']);
    const job=r.job;
    check(typeof job==='string'&&Object.hasOwn(titles,job),'Unknown job.');
    if(op==='enable'){
      check(!active.has(job),'Already enabled.');
      book.grant(actor,job);active.add(job);
    }
    check(active.has(job),'Job unavailable.');
    const v=book.inspect(actor,job);
    switch(op){
      case 'save':
        check(v.examples,'No examples yet.');
        return save(definition,model,job,book.save(actor,job));
      case 'load':{
        check(!v.examples&&!v.canRedo&&!v.canUndo,'Load into an empty job.');
        const {revision,expected}=unpack(definition,model,job,r.data,r.approved);
        await book.install(actor,job,revision,expected);
        break;
      }
      case 'forget':
        book.revoke(actor,job);active.delete(job);return {forgotten:job};
      case 'undo':check(v.canUndo,'Nothing to undo.');book.undo(actor,job);break;
      case 'redo':check(v.canRedo,'Nothing to redo.');book.redo(actor,job);break;
      case 'enable':break;
      default:throw new Invalid('Unknown operation.');
    }
    return {job,...brief(book.inspect(actor,job))};
  }

  try{
    await restore(root,true);
    await send({ready:true,thread:root.snap.signature,model});
    for await(const frame of frames){
      const start=now();steps++;
      let ok=true,result;
      try{result=await execute(frame);}
      catch(e){
        if(!(e instanceof Invalid))throw e;
        ok=false;result={error:e.message};
      }
      // The scheduler resets on admission and on completion. Leave the user's current chat loaded.
      await restore(current,true);
      const receipt={n:steps,ok,thread:current.snap.signature,positions:current.ids.length,ms:now()-start};
      log('handled',{...receipt,op:ok?frame.op:'invalid',...mem()});
      await send({...receipt,...result});
      if(result.closing)break;
    }
    const live=await probe(0,null,'chat',current,'visible');
    book?.close(actor);book=null;
    common.snap.destroy();commonLive=false;
    await restore(current,true);
    assert.deepEqual(await probe(0,null,'chat',current,'removed'),live);
    assert.deepEqual(await probe(0,null,'chat',root,'originalAgain'),original);
    await reset();await push(chat);
    assert.equal(await signature(),root.snap.signature);
    let n=chat.length;
    for(const r of changes){
      await push(r.delta);n+=r.delta.length;
      assert.equal(await signature(),r.digest);
    }
    assert.equal(n,current.ids.length);
    // Capture a fresh, independent snapshot from the token-only reconstruction.
    const rebuilt=await cache(current.ids,['rebuild','start']);
    try{
      assert.equal(rebuilt.snap.signature,current.snap.signature);
      assert.deepEqual(await probe(0,null,'chat',rebuilt,'recomputed'),live);
    }finally{rebuilt.snap.destroy();}
    log('verified',{turns:changes.length,n,original:root.snap.signature,history:current.snap.signature,
      probes:key(live),ms:now()-began,...mem()});
    await restore(current,true);
  }finally{
    book?.close(actor);
    if(current!==root)current.snap.destroy();
    root.snap.destroy();
    await room.close();
    if(commonLive)common.snap.destroy();
    const final=shelf();
    for(const s of Object.values(final))assert.equal(s.retained.bufferBytes,0);
    log('released',{...final,...mem()});
  }
}
