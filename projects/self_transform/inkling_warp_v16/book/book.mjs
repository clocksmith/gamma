// One local owner, one scheduler. Only accept typed feedback from the caller.
// A lesson cannot authorize its own use. No application action is available here.
import assert from 'node:assert/strict';
import {encode, decode, moves, sha} from '../branch/lesson.mjs';
import {catalog} from '../catalog.mjs';

const tick=()=>performance.now();
const key=x=>sha(Buffer.from(JSON.stringify(x)));
const digest=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const pair=y=>typeof y==='string'&&/^[01]{2}$/.test(y);
const cap=16;

export function lessonBook({owner,model,profile,jobs,headers,grammar,common,
                            restore,cache,choose,push,stats,deviceReader}) {
  assert(typeof owner==='string'&&owner.length&&digest(model)&&digest(profile));
  const definitions=new Map();
  for(const [id,h] of Object.entries(jobs)){
    assert(/^[a-z][a-z0-9-]{0,31}$/.test(id)&&digest(h)&&Object.hasOwn(headers,id));
    definitions.set(id,{job:h,model,profile,header:headers[id].slice()});
  }
  assert(definitions.size>0&&new Set(Object.values(jobs)).size===definitions.size);
  const {parts,tokens,end}=structuredClone(grammar);
  const map=new Map();
  let serial=0,busy=false,closed=false,pending=null;
  const idle=(actor,settling=false)=>{
    assert(actor===owner,'Wrong owner');
    assert(!busy&&!closed,'Book unavailable');
    assert(settling||!pending,'Settle the previous recommendation');
  };
  function access(job){
    assert(map.has(job),'Lesson unavailable');
    return map.get(job);
  }
  function grant(actor,job){
    idle(actor);
    assert(definitions.has(job)&&!map.has(job));
    map.set(job,{current:null,back:null,forward:null});
  }
  function release(s){
    if(s&&!s.empty)s.cache.snap.destroy();
  }
  function clear(entry){
    for(const k of ['current','back','forward'])release(entry[k]);
  }
  function revoke(actor,job){
    idle(actor);
    clear(access(job));
    map.delete(job);
  }
  function summary(s){
    if(!s)return {examples:0,approval:null,bytes:0};
    const readers=s.files.map(x=>x.approved);
    return {examples:s.n,approval:s.approval,lesson:s.lesson.digest,readers,
      bytes:s.lesson.file.length+s.files.reduce((a,x)=>a+x.data.length,0),
      history:s.cache.snap.signature,positions:s.cache.ids.length};
  }
  function inspect(actor,job){
    idle(actor);
    const x=access(job);
    return {...summary(x.current),canUndo:x.back!==null,canRedo:x.forward!==null};
  }
  function totals(actor){
    idle(actor);
    const result={enabled:map.size,activeBytes:0,retainedBytes:0,versions:0};
    for(const x of map.values()){
      result.activeBytes+=summary(x.current).bytes;
      for(const s of [x.back,x.current,x.forward])if(s&&!s.empty){
        result.retainedBytes+=summary(s).bytes;
        result.versions++;
      }
    }
    return result;
  }
  // A single reversible change per job. Empty is a valid prior state.
  function undo(actor,job){
    idle(actor);
    const x=access(job);
    assert(x.current&&!x.forward&&x.back,'No change to undo');
    x.forward=x.current;
    x.current=x.back.empty?null:x.back;
    x.back=null;
    return inspect(actor,job);
  }
  function redo(actor,job){
    idle(actor);
    const x=access(job);
    assert(!x.back&&x.forward,'No change to redo');
    x.back=x.current??EMPTY;
    x.current=x.forward;
    x.forward=null;
    return inspect(actor,job);
  }
  function save(actor,job){
    idle(actor);
    const s=access(job).current;
    assert(s,'Empty lesson');
    return {file:Buffer.from(s.lesson.file),readers:s.files.map(x=>Buffer.from(x.data)),approval:s.approval};
  }
  const approval=(lesson,files)=>key([lesson.digest,...files.map(x=>x.approved)]);
  function open(job,s){
    const d=definitions.get(job);
    const bank=catalog(model,profile,'small');
    if(s)bank.restore(d.job,s.files);
    return bank;
  }
  function dispose(){
    if(!pending)return;
    for(const r of pending.readings)r.handoff?.snap.destroy();
    pending=null;
  }
  function decline(actor,ticket){
    idle(actor,true);
    assert(pending&&pending.ticket===ticket,'Stale response');
    dispose();
  }
  async function ask(actor,items,{teach=false,signal,onChoice}={}){
    idle(actor);
    assert(Array.isArray(items)&&items.length>=1&&items.length<=2);
    const names=new Set();
    const copy=items.map(({job,message})=>{
      const x=access(job);
      assert(!names.has(job));names.add(job);
      assert(!teach||!x.current||x.current.n<cap,'Feedback window full');
      const ids=message.slice();
      // Use the existing file validator even if the owner never records this item.
      encode(definitions.get(job),[{message:ids,label:'00'}]);
      return {job,message:ids};
    });
    busy=true;
    const readings=[];
    try{
      const results=[];
      for(const [index,{job,message}] of copy.entries()){
        signal?.throwIfAborted();
        const item=access(job).current;
        const prefix=item?.cache??common;
        const begin=tick();
        await restore(prefix);
        const loaded=tick();
        const d=definitions.get(job);
        const head=(item?[]:d.header).concat(message,parts[0]);
        const fields=[],blocks=[];
        let total=0;
        const row={job,message,handoff:null};
        readings.push(row);
        for(let c=0;c<2;c++){
          signal?.throwIfAborted();
          const ids=c?[tokens[fields[0].chosen],...parts[1]]:head;
          total+=ids.length;
          assert(prefix.ids.length+total<8188);
          deviceReader.arm(prefix.ids.length+total);
          const answer=await choose(ids,['0','1']);
          blocks.push(await deviceReader.finish());
          fields.push(answer);
          onChoice?.(index,c);
          signal?.throwIfAborted();
          if(!c&&teach)row.handoff=await cache(prefix.ids.concat(head),['job','pending']);
        }
        const gaps=fields.map(f=>f.scores[1]-f.scores[0]);
        row.bank=open(job,item);
        row.reader=row.bank.ask(d.job,gaps,blocks);
        const {prediction,base,scores}=row.reader.result;
        assert.equal(fields.map(f=>f.chosen).join(''),base);
        for(let c=0;c<2;c++)assert.equal(row.reader.alone(c),scores[c]);
        results.push({job,base,prediction,scores:scores.slice(),outputs:fields.map(x=>x.hash),
          samples:sha(Buffer.concat(blocks)),visits:stats(total),version:item?.approval??null,
          load:loaded-begin,ms:tick()-begin});
      }
      signal?.throwIfAborted();
      if(!teach)return {ticket:null,results};
      const ticket=key([model,profile,++serial,copy,results.map(x=>x.outputs)]);
      pending={ticket,readings};
      return {ticket,results};
    }finally{
      if(!pending)for(const r of readings)r.handoff?.snap.destroy();
      busy=false;
    }
  }
  async function confirm(actor,ticket,labels,{signal}={}){
    idle(actor,true);
    assert(pending&&pending.ticket===ticket,'Stale response');
    assert(Array.isArray(labels)&&labels.length===pending.readings.length&&labels.every(pair));
    const values=labels.slice(),staged=[];
    let committed=false;
    busy=true;
    try{
      for(const [i,r] of pending.readings.entries()){
        signal?.throwIfAborted();
        const {job,message,reader,bank,handoff}=r;
        const {current}=access(job),d=definitions.get(job),label=values[i];
        const prior=current?decode(d,current.lesson.file,current.lesson.digest):[];
        const lesson=encode(d,[...prior,{message,label}]);
        const n=decode(d,lesson.file,lesson.digest).length;
        reader.commit(label);
        const files=bank.freeze(d.job);
        const mark=approval(lesson,files);
        await restore(handoff);
        const answer=[tokens[label[0]],...parts[1],tokens[label[1]],...end];
        await push(answer);
        stats(answer.length);
        const saved=await cache(handoff.ids.concat(answer),['job','feedback']);
        staged.push({job,s:{cache:saved,lesson,n,files,approval:mark}});
        signal?.throwIfAborted();
        await restore(saved,true);
      }
      signal?.throwIfAborted();
      // Publish only after verification of every child on the device.
      const retired=[];
      for(const {job,s} of staged){
        const x=access(job);
        retired.push(x.back,x.forward);
        x.back=x.current??EMPTY;
        x.current=s;
        x.forward=null;
      }
      committed=true;
      for(const s of retired)release(s);
      return staged.map(({job,s})=>({job,...summary(s)}));
    }finally{
      if(!committed)for(const {s} of staged)release(s);
      dispose();
      busy=false;
    }
  }
  async function install(actor,job,data,expected,{signal}={}){
    idle(actor);
    const x=access(job);
    assert(!x.current&&!x.forward&&!x.back,'Revoke before replacement');
    assert(digest(expected)&&Array.isArray(data.readers)&&data.readers.length===2);
    assert(Buffer.isBuffer(data.file)&&data.file.length<=20480);
    assert(data.readers.every(r=>Buffer.isBuffer(r)&&r.length<=8192));
    const files=data.readers.map(raw=>({data:Buffer.from(raw),approved:sha(raw)}));
    const lesson={file:Buffer.from(data.file),digest:sha(data.file)};
    assert.equal(approval(lesson,files),expected,'Approval mismatch');
    const d=definitions.get(job),examples=decode(d,lesson.file,lesson.digest);
    assert(examples.length<=cap);
    open(job,{files});
    assert(files.every(({data})=>data.readUInt16LE(6)===examples.length));
    const steps=moves(d,examples,{parts,tokens,end});
    const ids=common.ids.slice();
    let saved;
    busy=true;
    try{
      signal?.throwIfAborted();
      await restore(common,true);
      for(const step of steps){
        signal?.throwIfAborted();
        await choose(step.ask,['0','1']);
        await push(step.answer);
        ids.push(...step.ask,...step.answer);
      }
      stats(ids.length-common.ids.length);
      saved=await cache(ids,['job','feedback']);
      await restore(saved,true);
      signal?.throwIfAborted();
      x.current={cache:saved,lesson,files,n:examples.length,approval:expected};
      saved=null;
      return summary(x.current);
    }finally{
      saved?.snap.destroy();
      busy=false;
    }
  }
  function close(actor){
    idle(actor,true);
    dispose();
    for(const x of map.values())clear(x);
    map.clear();
    closed=true;
  }
  return Object.freeze({grant,ask,confirm,decline,undo,redo,inspect,totals,save,revoke,install,close});
}
const EMPTY=Object.freeze({empty:true});
