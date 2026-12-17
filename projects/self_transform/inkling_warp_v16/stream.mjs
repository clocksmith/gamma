// Mixed private work on one persistent resident. The scheduler has no external tools.
import {appendFileSync,writeFileSync,existsSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {resident} from './session.mjs';
import {key,sha} from './rivals.mjs';
import {BYTES} from './states.mjs';
import {variants} from './memory.mjs';
import {catalog} from './catalog.mjs';

const now=()=>performance.now();

export async function run({identity,pack,deviceReader,out,reset,restore,push,choose,cache,
                           log,mem,stats,probe,activity}){
  const {chat,role,mode,grammar,cases,headers,jobs,profile}=pack;
  const config={
    smoke:{n:6,nFeedback:4},plain:{n:480,nFeedback:320},
    cache:{n:480,nFeedback:320},retrieve:{n:480,nFeedback:320}
  }[mode];
  assert(config && chat.length===3000 && cases.length===config.n && pack.feedback.length===config.nFeedback);
  const {tokens,parts,end}=grammar;
  const store=join(out,'samples.f32');
  assert(!existsSync(store)&&parts.length===2);
  const model=identity.slice('sha256:'.length);
  const banks=Object.fromEntries(variants.map(k=>[k,catalog(model,profile,k)]));
  const known=[],entries=new Map();
  let peakHost=0;
  async function save(name,ids){
    const item=await cache(ids,['job',name]);
    return item;
  }
  let t=now();
  await reset();await push(chat);
  const root=await save('chat',chat);
  log('root',{n:chat.length,ms:now()-t,history:root.snap.signature,ticket:root.ticket,
    bytes:root.snap.size,...stats(chat.length),...mem()});
  const original=await probe(0,null,'chat',root,'old');
  t=now();
  await restore(root);await push(role);
  const common=await save('role',chat.concat(role));
  log('role',{n:role.length,ms:now()-t,bytes:common.snap.size,history:common.snap.signature,
    ticket:common.ticket,...stats(role.length),...mem()});
  function hostBytes(extra=0){
    let b=root.snap.size+common.snap.size+extra;
    for(const e of entries.values())b+=e.snap.size;
    peakHost=Math.max(peakHost,b);return b;
  }
  const outcomes=[];
  let last=null,sample=0;
  const demo=j=>{
    assert(Number.isInteger(j)&&j>=0&&known[j]);
    const [a,b]=known[j];
    return [...cases[j].message,...parts[0],tokens[a],...parts[1],tokens[b],...end];
  };
  const session=await resident({identity,log,reset,done:reset,
    async bind(list){assert.deepEqual(list,[]);},
    async run(req){
      const {i,repeat}=req.context;
      const q=cases[i], job=q.job;
      assert.equal(req.messages[0].content,q.text);
      assert(!last&&jobs[job]);
      const before=activity(),a=now();
      const entry=entries.get(job)??common;
      await restore(entry);
      const loaded=now();
      const nearest=mode==='retrieve'?q.near:[];
      for(const j of nearest)assert(j<i&&cases[j].job===job);
      const head=entry===common?headers[job]:[];
      const ids=head.concat(nearest.flatMap(demo),q.message,parts[0]);
      const samples=[],fields=[],spans=[];
      let n=0,handoff=null;
      for(let j=0;j<2;j++){
        const part=j?[tokens[fields[0].chosen],...parts[1]]:ids;
        n+=part.length;
        deviceReader.arm(entry.ids.length+n);
        const f=await choose(part,['0','1']);
        const start=now(),view=await deviceReader.finish();
        assert.equal(view.byteLength,BYTES);
        spans.push({n,ms:now()-a,copy:now()-start});
        samples.push(view);fields.push(f);
        if(!j&&mode==='cache'&&!repeat&&i<config.nFeedback){
          const h=now();
          handoff=await save('handoff',entry.ids.concat(ids));
          hostBytes(handoff.snap.size);
          spans[j].archive=now()-h;
        }
      }
      const row=Buffer.concat(samples),tag=sha(row),offset=sample++*2*BYTES;
      const gaps=fields.map(f=>f.scores[1]-f.scores[0]);
      const learn=(mode==='smoke'||mode==='plain');
      const replies={};
      const proposed={};
      if(learn)for(const k of variants){
        const start=now(),r=banks[k].ask(jobs[job],gaps,samples);
        const one=now();r.alone(0);r.alone(1);
        replies[k]=r;
        proposed[k]={...r.result,ms:r.ms,bind:r.bind,inference:r.inference,
          independent:now()-one,full:now()-start};
      }
      const beforeLog=now();
      appendFileSync(store,row);
      // At this point the result cannot depend on the correction for this request.
      last={handoff,replies,job,chosen:fields.map(r=>r.chosen).join('')};
      log('predicted',{i,repeat,job,digest:key(q),prefix:entry.ticket,prefixSize:entry.ids.length,load:loaded-a,
        fields,spans,n,proposed,offset,tag,copyRecord:now()-beforeLog,wall:now()-a,
        ...stats(n),before,after:activity(),...mem()});
      return {fields,tag,votes:Object.fromEntries(Object.entries(proposed).map(([k,v])=>[k,v.prediction]))};
    }
  });
  async function update(i,repeat){
    const start=now(),h=last; last=null;
    assert(h);
    const {handoff,replies,job}=h;
    const feedback=!repeat&&i<config.nFeedback?pack.feedback[i]:null;
    const results={};
    for(const [k,r] of Object.entries(replies))results[k]=r.commit(feedback);
    let stored=null;
    if(feedback!==null){
      assert.equal(known.length,i);known.push(feedback);
      if(mode==='cache'){
        const repair=now();
        assert(handoff);
        await restore(handoff);
        const suffix=[tokens[feedback[0]],...parts[1],tokens[feedback[1]],...end];
        await push(suffix);
        const z=await save('feedback',handoff.ids.concat(suffix));
        hostBytes(handoff.snap.size+z.snap.size);
        stored={prior:handoff.ticket,next:z.ticket,bytes:z.snap.size,
          signature:z.snap.signature,ms:now()-repair,n:suffix.length,...stats(suffix.length)};
        handoff.snap.destroy();
        entries.get(job)?.snap.destroy();
        entries.set(job,z);
      }
    }else assert(!handoff);
    log('feedback',{i,repeat,label:feedback,changed:feedback===null?null:h.chosen!==feedback,
      results,stored,host:hostBytes(),peakHost,elapsed:now()-start,...mem()});
  }
  const submit=async(i,repeat=false)=>{
    const res=await session.submit({threadId:'user-feedback',
      text:cases[i].text,context:{i,repeat},maxOutputTokens:4});
    await update(i,repeat);
    return res;
  };
  try{
    for(let i=0;i<cases.length;i++){
      outcomes.push(await submit(i));
      if(i+1===config.nFeedback){
        const t=now();await restore(root,true);
        assert.deepEqual(await probe(0,null,'chat',root,'after-learning'),original);
        log('checkpoint',{i,history:root.snap.signature,ms:now()-t,...mem()});
      }
    }
    // Revisit every job after intervening requests with no further learning.
    const start=now();
    const n=mode==='smoke'?2:20;
    for(let i=config.nFeedback;i<config.nFeedback+n;i++)
      assert.deepEqual(await submit(i,true),outcomes[i]);
    log('repeated',{n,ms:now()-start,count:sample,...mem()});
    if(mode==='smoke'||mode==='plain'){
      mkdirSync(join(out,'catalog'),{mode:0o700});
      for(const k of variants){
        const db=banks[k],begin=now(),prior=db.state();
        const all=[...new Set(cases.map(q=>q.job))].sort();
        let size=0;
        for(const job of all){
          assert(/^j[0-9]{2}$/.test(job));
          const h=jobs[job],pair=db.freeze(h);
          assert(db.forget(h));
          for(let j=0;j<2;j++){
            size+=pair[j].data.length;
            writeFileSync(join(out,'catalog',job+'-'+j+'-'+k+'.bin'),pair[j].data,{flag:'wx',mode:0o600});
          }
          db.restore(h,pair);
          assert.equal(db.state(),prior);
        }
        assert.equal(size,db.bytes());
        log('catalog',{kind:k,digest:prior,bytes:size,ms:now()-begin,jobs:all.length});
      }
    }
    const t=now();
    for(const v of entries.values())v.snap.destroy();
    entries.clear();
    await restore(root,true);
    assert.deepEqual(await probe(0,null,'chat',root,'restored'),original);
    log('restored',{history:root.snap.signature,count:sample,ms:now()-t,peakHost,...mem()});
  }finally{
    await session.close();root.snap.destroy();common.snap.destroy();
  }
}
