// A receiving peer loads previously approved examples and decisions. No fitting.
import {readFileSync,appendFileSync} from 'node:fs';
import {join} from 'node:path';
import {resident} from './session.mjs';
import {key,sha} from './rivals.mjs';
import {readSkill} from './skill.mjs';
import {catalog} from './catalog.mjs';
import assert from 'node:assert/strict';

const now=()=>performance.now();

export async function run({identity,pack,out,reset,restore,push,choose,cache,log,mem,stats,probe,
                           activity,shelf,deviceReader}){
  const {chat,role,cases,grammar,jobs,approval,profile}=pack;
  const {tokens,parts}=grammar;
  const model=identity.slice('sha256:'.length),book=catalog(model,profile,'small');
  const size=pack.mode==='smoke'?2:20,total=cases.length;
  assert(total===(size===2?2:160)&&Object.keys(approval).length===size);
  assert(!('feedback' in pack));
  const live=new Map();
  let t=now();
  await reset();await push(chat);
  const root=await cache(chat,['job','chat']);
  log('root',{n:chat.length,ms:now()-t,history:root.snap.signature,ticket:root.ticket,
    bytes:root.snap.size,...stats(chat.length),...mem()});
  const original=await probe(0,null,'chat',root,'old');
  t=now();await restore(root);await push(role);
  const common=await cache(chat.concat(role),['job','role']);
  log('role',{n:role.length,ms:now()-t,history:common.snap.signature,ticket:common.ticket,
    bytes:common.snap.size,...stats(role.length),...mem()});

  async function load(j){
    const begin=now();
    assert(/^j[0-9][0-9]$/.test(j));
    const data=readFileSync('skills/'+j+'.skill');
    const {records,steps}=readSkill(data,pack,model,j,approval);
    const read=now();
    await restore(common,true);
    const start=now(),ids=[...common.ids];
    for(const s of steps){
      await choose(s.ask,['0','1']);
      await push(s.answer);
      ids.push(...s.ask,...s.answer);
    }
    const n=ids.length-common.ids.length,statsNow=stats(n);
    const save=now();
    const fresh=await cache(ids,['job','feedback']);
    const check=now();
    try{
      await restore(fresh,true);
      book.restore(jobs[j],records);
      live.set(j,fresh);
    }catch(e){fresh.snap.destroy();throw e;}
    log('installed',{job:j,n,lesson:sha(data),bytes:data.length,count:steps.length,read:read-begin,
       prepare:start-read,run:save-start,save:check-save,verify:now()-check,ms:now()-begin,
       ticket:fresh.ticket,history:fresh.snap.signature,files:book.bytes(),pages:shelf().retained,
       ...statsNow,...mem()});
  }

  const session=await resident({identity,log,reset,done:reset,async bind(list){assert.deepEqual(list,[]);},
    async run(req){
      const {i,repeat}=req.context,q=cases[i],job=q.job;
      assert.equal(req.messages[0].content,q.text);
      const start=now(),before=activity();
      const cold=!live.has(job);
      if(cold)await load(job);
      const entry=live.get(job);
      const warm=now();await restore(entry);const begin=now();
      const fields=[],samples=[];
      let n=0;
      for(let k=0;k<2;k++){
        const step=k===0?q.message.concat(parts[0]):[tokens[fields[0].chosen],...parts[1]];
        n+=step.length;
        deviceReader.arm(entry.ids.length+n);
        fields.push(await choose(step,['0','1']));
        samples.push(await deviceReader.finish());
      }
      const decide=now();
      const answer=book.ask(jobs[job],fields.map(x=>x.scores[1]-x.scores[0]),samples);
      const main=now();
      for(const f of [0,1])answer.alone(f);
      answer.commit(null);
      const extra=now();
      const raw=Buffer.concat(samples),tag=sha(raw);
      assert.equal(raw.length,2*55296);
      appendFileSync(join(out,'samples.f32'),raw);
      const state=stats(n);
      const item={fields,tag,prefix:entry.ticket,vote:answer.result,order:state.routes};
      log('answer',{i,repeat,job,cold,n,source:key(q),...item,firstUse:warm-start,restore:begin-warm,
        decode:decide-begin,readout:main-decide,alone:extra-main,ms:now()-start,before,after:activity(),...state,...mem()});
      return item;
    }});
  const submit=(i,repeat=false)=>session.submit({threadId:'transferred',text:cases[i].text,
     context:{i,repeat},maxOutputTokens:4});
  try{
    const outcomes=[];
    for(let i=0;i<total;i++)outcomes.push(await submit(i));
    assert.equal(live.size,size);
    for(let i=0;i<size;i++)assert.deepEqual(await submit(i,true),outcomes[i]);
    log('repeated',{count:size,pages:shelf().retained,approval:book.state(),files:book.bytes(),...mem()});
    const start=now();
    for(const [job,item] of live){
      assert(book.forget(jobs[job]));
      item.snap.destroy();
    }
    live.clear();assert.equal(book.bytes(),0);
    common.snap.destroy();
    await restore(root,true);
    assert.deepEqual(await probe(0,null,'chat',root,'restored'),original);
    log('restored',{history:root.snap.signature,ms:now()-start,...mem()});
  }finally{
    await session.close();root.snap.destroy();
    const summary=shelf();assert.equal(summary.retained.bufferBytes,0);
    log('released',{...summary,...mem()});
  }
}
