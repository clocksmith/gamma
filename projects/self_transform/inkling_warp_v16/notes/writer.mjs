// Autonomously compress the owner's decisions into two short plain-text conditions.
import assert from 'node:assert/strict';
import {writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {resident} from './session.mjs';
import {key,sha} from './rivals.mjs';

const now=()=>performance.now();
export async function run({identity,pack,out,reset,restore,push,choose,cache,log,mem,stats,probe,activity}){
  const {tasks,chat,limit,endline,profile}=pack;
  const boundaries=new Set(endline);
  assert(limit===28&&[2,20].includes(tasks.length)&&chat.length===3000);
  let init=now();
  await reset();await push(chat);
  const root=await cache(chat,['job','chat']);
  log('root',{n:chat.length,history:root.snap.signature,ticket:root.ticket,bytes:root.snap.size,
    ms:now()-init,...stats(chat.length),...mem()});
  const original=await probe(0,null,'chat',root,'old');
  const notes=[];
  const session=await resident({identity,log,reset,done:reset,async bind(a){assert.deepEqual(a,[]);},
    async run(req,options){
      const {job}=req.context;
      const row=tasks.find(x=>x.job===job);
      assert(row && row.title===req.messages[0].content);
      const start=now(),before=activity();
      await reset();
      // No preceding chat in the writer's context. This is a pure summary of this job.
      await push(row.prefix);
      const p=now();
      const item=await cache(row.prefix,['teach',job]);
      const load=now();
      const prefix={n:row.prefix.length,ticket:item.ticket,history:item.snap.signature,bytes:item.snap.size,
        read:p-start,save:load-p,...stats(row.prefix.length)};
      const records=[];
      try{
        for(const [field,q] of row.tails.entries()){
          const a=now();
          await restore(item,true);
          const b=now();
          const words=[],hashes=[];
          let ids=q,stop='limit',n=0;
          for(let i=0;i<limit;i++){
            options.signal.throwIfAborted();
            const y=await choose(ids,['0','1']);
            n+=ids.length;
            const w=y.unrestricted;
            assert(Number.isInteger(w)&&w>=0);
            hashes.push(y.hash);
            if(w>=200000||boundaries.has(w)){stop=w;break;}
            words.push(w);ids=[w];
          }
          assert(n===q.length+hashes.length-1);
          records.push({field,words,hashes,stop,n,load:b-a,write:now()-b,...stats(n)});
        }
      }finally{item.snap.destroy();}
      const record={job,model:identity,profile,task:row.digest,words:records.map(r=>r.words)};
      const data=Buffer.from(JSON.stringify(record)+'\n');
      assert(/^j[0-9]{2}$/.test(job)&&data.length<=1024);
      writeFileSync(join(out,job+'.note'),data,{mode:0o600,flag:'wx'});
      notes.push(sha(data));
      log('learned',{job,source:key(row),prefix,records,bytes:data.length,signature:sha(data),
        elapsed:now()-start,before,after:activity(),...mem()});
      return sha(data);
    }
  });
  try{
    for(const {job,title} of tasks){
      const s=await session.submit({threadId:'personal-guide',text:title,context:{job},maxOutputTokens:2*limit});
      assert.equal(s,notes.at(-1));
    }
    const t=now();
    await restore(root,true);
    assert.deepEqual(await probe(0,null,'chat',root,'restored'),original);
    log('restored',{count:notes.length,digest:key(notes),history:root.snap.signature,ms:now()-t,...mem()});
  }finally{await session.close();root.snap.destroy();}
}
