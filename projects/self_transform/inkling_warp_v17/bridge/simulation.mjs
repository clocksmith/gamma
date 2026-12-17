// Exercise the real receiving scheduler against the recorded source observations.
import assert from 'node:assert/strict';
import {readFileSync,mkdtempSync,writeFileSync,symlinkSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';
const [pkg,source,receiverPath]=process.argv.slice(2);
const cwd=resolve(pkg);
const {run}=await import(pathToFileURL(join(cwd,'worker/doppler/review.mjs')));
const read=(path,name)=>readFileSync(join(path,name));
const data=JSON.parse(read(cwd,'inputs.json'));
const controls=JSON.parse(readFileSync(receiverPath));
const feed=read(source,'events.jsonl').toString().trim().split('\n').map(x=>JSON.parse(x));
const files=read(source,'features.f32');
const block=mkdtempSync(join(tmpdir(),'draft-'));
symlinkSync(join(cwd,'approved'),join(block,'approved'));
const out=mkdtempSync(join(block,'test-'));
const inputs=new Map();
for(const [index,s] of Object.entries(data.cases)){
 const k=JSON.stringify([...data.headers[s.job].set,...s.message,...data.grammar.parts.set[0]]);
 assert(!inputs.has(k));
 inputs.set(k,feed.find(x=>x.event==='advice'&&x.kind==='stream'&&x.id===s.id).views[0]);
}
let next=null,at=0,chosen=null,peak=0;
const history=x=>feed.find(k=>k.event===x).history;
const facts=feed.find(k=>k.event==='recall').report;
const log=[];
const model='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
await run({identity:'sha256:'+model,out,pack:data,
 async reset(){at=0;},async restore(item){at=item.ids.length;},
 async cache(ids,n){assert.equal(ids.length,at);peak++;return {ids,snap:{signature:history(n[1]==='start'?'root':'role'),destroy(){peak--;}}};},
 async push(ids){at+=ids.length;},async probe(){return facts;},
 log:(event,q)=>log.push({event,...q}),mem:()=>({}),shelf:()=>({}),
 deviceReader:{
   arm(n){next=n;},
   async finish(){const m=chosen.offset;return files.subarray(m,m+55296);}
 },
 async choose(ids,options){
   assert.equal(next,at+ids.length);
   assert.deepEqual(options,['00','10','01','11']);
   chosen=inputs.get(JSON.stringify(ids));
   return chosen.fields[0];
 },
 stats(n){
   if(!chosen)return {};
   const {routes,visits,dispatchGroups,upload}=chosen;
   assert.equal(visits,n*48);
   return {routes,visits,dispatchGroups,upload};
 }});
assert.equal(peak,0);
const rows=log.filter(r=>r.event==='answer');
const closed=log.find(r=>r.event==='closed');
assert.equal(closed.attempts,rows.length);
assert.equal(rows.length,data.cases.length+Object.keys(data.registry).length*2);
for(const v of rows)for(const p of v.roles)assert.deepEqual(v.decision[p],controls.records[v.id][p]);
console.log('requests',rows.length,'removals',rows.filter(q=>q.roles.length===1).length,'released',peak===0);
