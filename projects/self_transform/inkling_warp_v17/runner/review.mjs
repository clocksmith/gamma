// Paired project study. The language model may only make suggestions.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,appendFileSync} from 'node:fs';
import {join} from 'node:path';
import {sha,key} from './rivals.mjs';
import {resident} from './session.mjs';

const now=()=>performance.now();
const projects=[0,1];
const formats=['alone','together','set'];
const setChoices=['00','10','01','11'];
const binary=['0','1'];
const slot=(job,index)=>job+'-'+index;
const history=item=>item.snap.signature;
const noResult=Symbol('idle');
const encode=record=>Buffer.from(JSON.stringify(record)+'\n');

export async function run(io){
  const {identity,out,pack,reset,restore,cache,choose,push,stats,deviceReader,probe,log,mem,shelf,activity}=io;
  const {role,chat,mode,grammar,cases,headers,definition,toy}=pack;
  const {tokens,parts,end}=grammar;
  const style=formats.includes(mode)?mode:'set',remember=formats.includes(mode);
  const n=pack.feedback.length;
  assert([...formats,'plain','retrieve'].includes(mode));
  const names=Object.keys(headers).sort();
  assert.equal(names.length,toy?2:20);
  assert.equal(n,toy?4:320);
  assert.equal(cases.length,toy?6:480);
  assert.equal(chat.length,3000);
  const samples=join(out,'features.f32');
  writeFileSync(samples,'',{flag:'wx',mode:0o600});
  const entries=new Map(),files=new Map(),answers=new Map(),cold=new Map();
  let t=now(),offset=0;
  await reset();await push(chat);
  const root=await cache(chat,['job','start']);
  log('root',{n:chat.length,history:history(root),ms:now()-t,...stats(chat.length),...mem()});
  const facts=await probe(0,null,'chat',root,'old');
  t=now();
  await restore(root,true);await push(role);
  const common=await cache(chat.concat(role),['job','role']);
  log('role',{n:role.length,history:history(common),ms:now()-t,...stats(role.length),...mem()});
  const loaded=()=>shelf().lessons;
  function tail(fmt,truth){
    if(fmt==='set')return [tokens[truth],...end];
    if(fmt==='alone')return [tokens[truth],...end];
    return [tokens[truth[0]],...parts.together[1],tokens[truth[1]],...end];
  }
  function init(job,p){
    return {model:identity,task:definition[job],project:p,version:1,profile:key([role,grammar,history(common)]),lessons:[]};
  }
  function current(job,p){
    return files.get(slot(job,p))??init(job,p);
  }
  function demo(job,i){
    const q=cases[i];
    const pair=projects.map(p=>current(job,p).lessons.find(x=>x.id===q.id));
    assert.equal(q.job,job);
    assert(pair.every(x=>x&&x.text===q.text));
    return q.message.concat(parts.set[0],tail('set',pair.map(x=>x.ans).join('')));
  }
  function head(q,fmt,ref,near){
    const prefix=ref===common?headers[q.job][fmt]:[];
    return prefix.concat(near.flatMap(i=>demo(q.job,i)),q.message,parts[fmt][0]);
  }
  let task=null,outcome=noResult;
  const room=await resident({identity,log,reset,done:reset,
    async bind(list){assert.deepEqual(list,[]);},
    async run(req,{signal}){
      const {q,paths,near,learn}=task;
      assert.equal(req.messages[0].content,q.text);
      assert.equal(outcome,noResult);
      const rows=[];
      for(const {fmt,index,prefix} of paths){
        const start=now();
        await restore(prefix);
        const ready=now(),first=head(q,fmt,prefix,near);
        const replies=[],blocks=[];
        let count=0,handoff=null;
        for(let j=0;j<parts[fmt].length;j++){
          signal.throwIfAborted();
          const words=j?[tokens[replies[0].chosen],...parts[fmt][1]]:first;
          count+=words.length;
          deviceReader.arm(prefix.ids.length+count);
          const choice=await choose(words,fmt==='set'?setChoices:binary);
          blocks.push(await deviceReader.finish());
          replies.push(choice);
          if(j===0 && learn)handoff=await cache(prefix.ids.concat(first),['job','before']);
        }
        const raw=Buffer.concat(blocks);
        assert.equal(raw.length,55296*replies.length);
        const record={fmt,index,history:history(prefix),position:prefix.ids.length,
          fields:replies,feature:sha(raw),offset,n:count,...stats(count)};
        offset+=raw.length;
        appendFileSync(samples,raw);
        rows.push({record,handoff,load:ready-start,ms:now()-start});
      }
      outcome=rows;
      return rows.map(x=>x.record.fields.map(y=>y.chosen).join('')).join('');
    }
  });
  async function ask(q,kind,solo=null){
    const start=now(),before=activity();
    const normal=solo===null,learn=kind==='stream'&&q.i<n&&remember;
    const paths=normal?(style==='alone'?projects:[2]).map(index=>({
      fmt:style,index,prefix:entries.get(slot(q.job,index))??common
    })):[solo];
    const near=normal&&mode==='retrieve'?q.near:[];
    assert(near.every(i=>i<q.i&&i<n));
    task={q,paths,near,learn};
    const context={kind,i:q.i,mode,index:normal?null:solo.index};
    const prediction=await room.submit({threadId:'projects',text:q.text,context});
    const rows=outcome;
    task=null;outcome=noResult;
    assert(normal?setChoices.includes(prediction):binary.includes(prediction));
    const witness=key([prediction,rows.map(({record:{offset,...v}})=>v)]);
    if(normal){
      if(kind==='stream')answers.set(q.i,witness);
      else assert.equal(answers.get(q.i),witness);
    }
    log('advice',{...context,job:q.job,id:q.id,prediction,witness,near,
      views:rows.map(({record,load,ms})=>({...record,load,ms})),before,after:activity(),
      ms:now()-start,...mem()});
    return rows;
  }
  async function confirm(q,proposals){
    const start=now(),truth=pack.feedback[q.i];
    assert(setChoices.includes(truth));
    const stage=[];
    if(remember)for(const {record:{index,fmt},handoff} of proposals){
      const v=index===2?truth:truth[index],words=tail(fmt,v);
      const k=slot(q.job,index);
      await restore(handoff);
      await push(words);
      const next=await cache(handoff.ids.concat(words),['job','confirmed']);
      const work=stats(words.length);
      await restore(next,true);
      stage.push({k,next,proof:{index,history:history(next),n:words.length,position:next.ids.length,...work}});
    }
    for(const {k,next} of stage){
      entries.get(k)?.snap.destroy();
      entries.set(k,next);
    }
    for(const x of proposals)x.handoff?.snap.destroy();
    const revisions=[];
    if(mode!=='plain')for(const p of projects){
      const u=current(q.job,p);
      u.lessons.push({id:q.id,text:q.text,ans:truth[p]});
      files.set(slot(q.job,p),u);
      revisions.push(sha(encode(u)));
    }
    log('confirmed',{i:q.i,job:q.job,truth,revisions,proof:stage.map(x=>x.proof),ms:now()-start,
         stored:loaded().retained,...mem()});
  }
  async function save(){
    const start=now();
    const receipts={};
    let bytes=0;
    for(const [k,f]of files){
      const raw=encode(f),path=join(out,k+'.lesson');
      assert(/^(p\d\d|sample[12])-[01]$/.test(k));
      writeFileSync(path,raw,{flag:'wx',mode:0o600});
      const approved=sha(raw);
      assert.equal(sha(readFileSync(path)),approved);
      bytes+=raw.length;
      receipts[k]=approved;cold.set(k,approved);
    }
    log('exported',{bytes,receipts,ms:now()-start,stored:loaded().retained,...mem()});
  }
  async function remove(job,p){
    const start=now();
    const saved=slot(job,p),other=slot(job,1-p);
    // Revoke the other project. Invalidate every paired state before accessing the survivor.
    cold.delete(other);
    files.delete(other);
    const existing=entries.get(saved);
    for(const k of [other,slot(job,2)]){
      entries.get(k)?.snap.destroy();
      entries.delete(k);
    }
    const removedMS=now()-start;
    const approval=cold.get(saved),bytes=readFileSync(join(out,saved+'.lesson'));
    assert.equal(sha(bytes),approval);
    const f=JSON.parse(bytes);
    const {lessons,...info}=f,{lessons:unused,...intended}=init(job,p);
    assert.deepEqual(info,intended);
    assert.equal(lessons.length,toy?2:16);
    let restored=existing;
    const begin=now();
    let work=null,nTokens=0;
    if(!restored){
      await restore(common,true);
      let all=common.ids;
      for(const [i,x]of lessons.entries()){
        const r=cases.find(y=>y.id===x.id);
        assert.equal(r.job,job);assert.equal(r.text,x.text);assert(r.i<n&&binary.includes(x.ans));
        const words=head(r,'alone',i===0?common:null,[]);
        const a=tail('alone',x.ans);
        await choose(words,binary);
        await push(a);
        nTokens+=words.length+a.length;
        all=all.concat(words,a);
      }
      work=stats(nTokens);
      restored=await cache(all,['job','survivor']);
      entries.set(saved,restored);
    }
    await restore(restored,true);
    const spent=now()-start;
    log('removed',{job,survivor:p,approved:approval,reuse:Boolean(existing),removedMS,
         rebuildMS:now()-begin,nTokens,work,history:history(restored),ms:spent,...mem()});
    const first=cases.slice(n).find(q=>q.job===job);
    const [result]=await ask(first,'survivor',{fmt:'alone',index:p,prefix:restored});
    assert.equal(result.record.history,history(restored));
  }
  try{
    for(const q of cases){
      const rows=await ask(q,'stream');
      if(q.i<n)await confirm(q,rows);
      if(q.i===n-1)await save();
    }
    for(const name of names)await ask(cases.slice(n).find(q=>q.job===name),'again');
    if(mode!=='plain'){
      for(const p of projects)await remove(names[p],p);
    }
    assert.deepEqual(await probe(0,null,'chat',root,'restored'),facts);
    await restore(root,true);
    log('restored',{history:history(root),count:offset,stored:loaded().retained,...mem()});
  }finally{
    await room.close();
    for(const v of entries.values())v.snap.destroy();
    entries.clear();common.snap.destroy();root.snap.destroy();
    log('released',loaded());
  }
}
