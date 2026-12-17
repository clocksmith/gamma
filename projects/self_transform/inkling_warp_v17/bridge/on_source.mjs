// Check the JavaScript receiver on the original AMD observations, before any destination work.
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {receiver,id,permitted} from './reader.mjs';

const [packageRoot,run,after,output]=process.argv.slice(2);
const pkg=JSON.parse(readFileSync(join(packageRoot,'inputs.json')));
const replies=JSON.parse(readFileSync(join(after,'advice.json'))).results.change8.answers;
const samples=readFileSync(join(run,'features.f32'));
const tape=readFileSync(join(run,'events.jsonl'),'utf8').trim().split('\n').map(x=>JSON.parse(x));
const newItems=tape.filter(v=>v.event==='advice'&&v.kind==='stream'&&Object.hasOwn(replies,v.id));
assert.equal(newItems.length,pkg.cases.length);
assert.equal(newItems.length,Object.keys(replies).length);
const wrong=[],records={};
let negative=0,reads=0;
const deny=f=>{assert.throws(f);negative++;};
const reader=receiver(join(packageRoot,'approved'),pkg.registry,pkg.definition,f=>{reads++;return readFileSync(f);});
for(const [i,ev]of newItems.entries()){
  const {job,id:key}=ev, q=pkg.cases[i];
  assert.equal(job,q.job);assert.equal(q.id,key);assert.equal(ev.i,q.i);
  const input=ev.views[0];
  const scores=input.fields[0].scores;
  const x=samples.subarray(input.offset,input.offset+55296);
  assert.equal(id(x),input.feature);
  assert.equal(permitted[scores.indexOf(Math.max(...scores))],ev.prediction);
  const full=reader.reply(job,x,scores,['A','B']);
  records[key]=full;
  const value=full.A.decision+full.B.decision;
  if(value!==replies[key])wrong.push(key);
  for(const [p,r] of [['A','B'],['B','A']]){
    reader.remove(job,p);
    const n=reads;
    deny(()=>reader.reply(job,x,scores,[p]));
    assert.equal(reads,n);
    const single=reader.reply(job,x,scores,[r]);
    assert.deepEqual(single,{[r]:full[r]});
    assert.equal(reads,n+1);
    deny(()=>reader.add(job,p,pkg.registry[job][r]));
    const intended=pkg.registry[job][p];
    for(const k of ['checkpoint','job','role','question'])deny(()=>reader.add(job,p,{...intended,[k]:'X'}));
    reader.add(job,p,intended);
  }
  const broken=receiver(join(packageRoot,'approved'),pkg.registry,pkg.definition,f=>{
    const b=readFileSync(f);b[500]^=1;return b;
  });
  deny(()=>broken.reply(job,x,scores,['A']));
  deny(()=>reader.reply(job,x,[0,0,NaN,1],['B']));
}
const data=JSON.stringify({items:newItems.length,wrong,negative,reads,records})+'\n';
writeFileSync(output,data,{flag:'wx'});
console.log(newItems.length,wrong.length,negative,reads,id(Buffer.from(data)));
assert.equal(wrong.length,0);
