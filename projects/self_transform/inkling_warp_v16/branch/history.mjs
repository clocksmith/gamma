import {encode,decode,moves} from './lesson.mjs';
import {writeFileSync,readFileSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
const now=()=>performance.now();

export function journal(pack,model,out){
  const {cases,profile,headers,grammar,jobs}=pack;
  const id=job=>({job:jobs[job],profile,model,header:headers[job]});
  const files=new Map();
  const approved=new Map();
  function commit(i,label){
    const t=now();
    const {message,job}=cases[i];
    const key=id(job);
    const previous=files.has(job)?decode(key,files.get(job),approved.get(job)):[];
    const {file,digest}=encode(key,[...previous,{message,label}]);
    assert.equal(decode(key,file,digest).length,previous.length+1);
    files.set(job,file);approved.set(job,digest);
    return {job,n:previous.length+1,bytes:file.length,digest,ms:now()-t};
  }
  function bytes(){return [...files.values()].reduce((n,x)=>n+x.length,0);}
  function save(){
    const start=now();
    for(const [job,file] of files){
      assert(/^j[0-9]{2}$/.test(job));
      const path=join(out,job+'.local');
      writeFileSync(path,file,{flag:'wx',mode:0o600});
      const copy=readFileSync(path);
      decode(id(job),copy,approved.get(job));
      assert(file.equals(copy));
    }
    return {count:files.size,bytes:bytes(),ms:now()-start};
  }
  async function recover(entries,common,restore,choose,push,cache,stats){
    const job=[...files.keys()].sort()[0];
    const target=entries.get(job);
    const n=target.ids.length;
    const history=target.snap.signature;
    const ticket=target.ticket;
    const start=now();
    // Remove the complete physical job. Only its private feedback is reloaded.
    entries.delete(job);target.snap.destroy();
    files.delete(job);
    const key=id(job);
    const local=readFileSync(join(out,job+'.local'));
    const steps=moves(key,decode(key,local,approved.get(job)),grammar);
    const parsed=now();
    await restore(common,true);
    const prompt=now();
    const ids=common.ids.slice();
    for(const step of steps){
      await choose(step.ask,['0','1']);
      await push(step.answer);
      ids.push(...step.ask,...step.answer);
    }
    const response=now();
    assert.equal(ids.length,n);
    const visits=stats(n-common.ids.length);
    const fresh=await cache(ids,['job','feedback']);
    assert.equal(fresh.ticket,ticket);
    assert.equal(fresh.snap.signature,history);
    const saved=now();
    await restore(fresh,true);
    entries.set(job,fresh);files.set(job,local);
    return {job,n:n-common.ids.length,count:steps.length,ticket,history,...visits,
      load:parsed-start,share:prompt-parsed,read:response-prompt,store:saved-response,
      verify:now()-saved,ms:now()-start};
  }
  return Object.freeze({save,commit,bytes,recover});
}
