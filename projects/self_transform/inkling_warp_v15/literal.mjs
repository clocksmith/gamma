// Run only the pinned implementations against the in-memory fixture in scope.mjs.
// This phase receives English requests and recorded choices. It never reads expected outputs.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {parse,adapt,originals,hash,replay,revisions} from './scope.mjs';

const root=process.argv[2];
const tools=await originals(root);
const folder='receipts/partchat01/';
const events=readFileSync(folder+'events.jsonl');
assert.equal(hash(events),'4e43cd9847a7ec814abd36e0e2ec33911dfb6718e14962cea34279619f0fe84a');
const trace=events.toString().trim().split('\n').map(x=>JSON.parse(x));
const bytes=readFileSync(process.argv[3]);
assert.equal(hash(bytes),'b478d0b70d9edc07e6612dbc0d34f4fc93acc6d35546a485eec14c20278d443f');
const prompts=JSON.parse(bytes).questions.map(q=>q.text);
assert.equal(prompts.length,36);
const decisions=trace.filter(e=>e.event==='decision');
const all=['parser','brief','full','bare','four','hot','eighteen','activate'];
const modes=['each','common'];
const records=[];

function predicted(arm,index,v){
  const op=arm==='parser'
    ?trace.find(r=>r.event==='parser' && r.index===index && r.v===v)
    :decisions.find(r=>r.arm===(v?arm:'before') && r.index===index);
  assert(op && op.version!==1-v);
  return op.choice;
}

function propose(text,version,read){
  const p=parse(text);
  if(!p)return 'clarify';
  const c=read();
  if(c===4)return 'clarify';
  if(c===5){assert.equal(version,0);return 'unsupported';}
  assert(Number.isInteger(c)&&c>=0&&c<4);
  return adapt({...p,recursive:c>=2,ignoreCase:!!(c%2)},version);
}

for(const mode of modes)for(const arm of all)for(const [i,text] of prompts.entries()){
  const results=[];
  const consulted=[];
  for(const v of [0,1,0]){
    let used=false;
    const spec=propose(text,v,()=>{
      used=true;
      return predicted(arm,i,mode==='common'?1:v);
    });
    const action=spec==='clarify'?4:spec==='unsupported'?5:2*Number(spec.recursive)+Number(spec.ignoreCase);
    const attempt=await replay(tools[v],spec);
    const digest=hash(JSON.stringify([spec,attempt]));
    results.push([action,attempt.access.length,digest]);
    consulted.push(used);
  }
  assert.deepEqual(results[0],results[2]);
  assert(consulted.every(x=>x===consulted[0]));
  records.push({mode,arm,i,used:consulted[0],results});
}
console.log(JSON.stringify({sources:revisions,node:process.version,events:hash(events),input:hash(bytes),records}));
