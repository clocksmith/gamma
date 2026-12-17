// Use old physical state observations to exercise the receiving scheduler and data format.
// No inference, elapsed-time claims or new fit.
import {readFileSync,mkdirSync} from 'node:fs';
import strict from 'node:assert/strict';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
const [worker,source,path]=process.argv.slice(2).map(x=>resolve(x));
const out=join(path,'scratch');
mkdirSync(out,{recursive:true});
process.chdir(join(worker,'worker/doppler'));
const {readSkill}=await import(pathToFileURL(resolve('skill.mjs')));
const {run}=await import(pathToFileURL(resolve('review.mjs')));
const pack=JSON.parse(readFileSync(join(worker,'inputs.json')));
const events=readFileSync(join(source,'events.jsonl'),'utf8').trim().split('\n').map(JSON.parse);
const model=events[0].model,identity='sha256:'+model;
const samples=readFileSync(join(source,'samples.f32'));
const requests=events.filter(x=>x.event==='predicted'&&x.i>=pack.rounds*Object.keys(pack.jobs).length);
const jobIds=Object.keys(pack.approval);
strict(!('feedback' in pack));
for(const j of jobIds){
  const data=readFileSync('skills/'+j+'.skill');
  const attempt=(p=pack,arr=data,who=j)=>readSkill(arr,p,model,who,p.approval);
  const skill=attempt();strict.equal(skill.steps.length,pack.rounds);
  const other=jobIds.find(x=>x!==j);
  strict.throws(()=>attempt(pack,data,other));
  strict.throws(()=>attempt({...pack,chat:[...pack.chat,1]}));
  strict.throws(()=>attempt({...pack,role:[...pack.role,1]}));
  strict.throws(()=>attempt({...pack,approval:{}}));
  for(const n of [0,19,56,data.length-1]){
    const broken=Buffer.from(data);broken[n]^=1;
    strict.throws(()=>attempt(pack,broken));
  }
}
let current=0,arm=false,index=0,active=[],stored=0;
function log(event,row){
  if(event==='answer'){
    const r=requests[current++];
    strict.deepEqual(row.fields,r.fields);
    strict.equal(r.tag,row.tag);strict.equal(r.job,row.job);
    const expected=r.proposed.small;
    for(const [k,v] of Object.entries(row.vote))strict.deepEqual(v,expected[k]);
    strict.equal(index,2);index=0;
  }
}
function reset(){active=[];}
async function push(ids){active=active.concat(ids);}
async function choose(ids){
  await push(ids);
  if(!arm)return {};
  return requests[current].fields[index];
}
async function cache(ids){
  strict.deepEqual(ids,active);stored++;
  let live=true;
  return {ids:ids.slice(),ticket:String(ids.length),
    snap:{signature:'x',size:ids.length,isLive:()=>live,
      destroy(){strict(live);stored--;live=false;}}};
}
function restore(item){strict(item.snap.isLive());active=item.ids.slice();}
const deviceReader={
  arm(n){strict(!arm);arm=n;},
  finish(){
    strict.equal(active.length,arm);arm=false;
    const r=requests[current],off=r.offset+55296*index++;
    return samples.subarray(off,off+55296);
  }
};
await run({pack,identity,out,log,reset,restore,push,choose,cache,stats:()=>({routes:'routes'}),
  shelf:()=>({retained:{bufferBytes:stored}}),mem:()=>({}),probe:()=>[],activity:()=>0,deviceReader});
strict.equal(stored,0);strict.equal(current,requests.length);
strict.deepEqual(readFileSync(join(out,'samples.f32')),Buffer.concat(requests.map(r=>samples.subarray(r.offset,r.offset+110592))));
console.log('Scheduler replay matches all',current,'source votes and independent checks. Invalid transfers rejected.');
