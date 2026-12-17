// Private development worker. The only candidate for a released answer is a
// greedy decision from the same model on its complete verified causal history.
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
import {resident} from './session.mjs';
import {key,sha,hashOrder} from './rivals.mjs';

const now=()=>performance.now();
const methods=['serial','linear','joined'];
function bind(id,expected,grammar){
  const file=readFileSync('review.json');
  assert(file.length<=16384 && sha(file)===expected);
  const {sha256,...plan}=JSON.parse(file);
  assert.equal(sha256,key(plan));
  assert.equal(plan.format,'review-bool-v1');
  assert.equal(id,'sha256:'+plan.model);
  assert.deepEqual(plan.parts,grammar.parts);
  assert.deepEqual(plan.choices,[grammar.tokens['0'],grammar.tokens['1']]);
  assert.equal(plan.prefix.length,1072);
  return {plan,bytes:file.length};
}
function propose(text){
  const m=/^Record: (.+)\nQuestion: (.+)\nDraft: (.+)$/u.exec(text);
  assert(m);
  // The command is constant. User prose is carried only as JSON on stdin.
  const result=execFileSync('/usr/bin/python3',['-B','-c',
    'from checker import classify; import json,sys; print(classify(*json.load(sys.stdin)))'],
    {input:JSON.stringify(m.slice(1)),encoding:'utf8',timeout:5000}).trim();
  assert(/^[01]{4}$/.test(result));
  return result;
}

function verified(trace,offset,accepted,guess){
  const fields=trace.fields;
  assert.equal(fields.length,4-offset);
  assert(offset<=accepted.length);
  for(let j=0;j<fields.length;j++){
    const i=j+offset,f=fields[j];
    if(i<accepted.length){
      assert.equal(f.hash,accepted[i].hash);
      continue;
    }
    accepted.push(f);
    // The first differing output is still the true output. Only its
    // successors may have seen a bad token. Restart from verified input.
    if(f.chosen!==guess[i])break;
  }
  trace.accepted=accepted.length;
}

export async function run({identity,pack,reset,restore,push,cache,query,stock,snapshot,sequence,
  log,mem,stats,probe,activity}){
  const {cases,chat,packet,grammar}=pack;
  const t=now(),{plan,bytes}=bind(identity,packet,grammar);
  assert.equal(chat.length,3000);
  assert.equal(cases.length,64);
  const {prefix,parts,choices}=plan;
  assert.deepEqual(parts.map(x=>x.length),[5,4,4,3]);
  log('program',{bytes,id:packet,ms:now()-t});
  const u=now();
  await reset();await push(chat);
  const first=stats(chat.length);
  const base=await cache(chat,['private','chat']);
  log('root',{history:base.snap.signature,bytes:base.snap.size,ticket:base.ticket,
    ms:now()-u,...first,...mem()});
  const original=await probe(0,null,'chat',base,'old');
  const warm=now();
  await restore(base);await push(prefix);
  const usage=stats(prefix.length);
  const role=await cache(chat.concat(prefix),['private','fixed']);
  log('role',{history:role.snap.signature,bytes:role.snap.size,ticket:role.ticket,
    ms:now()-warm,n:prefix.length,...usage,...mem()});
  const session=await resident({identity,log,reset,done:reset,
    async bind(items){assert.deepEqual(items,[]);},
    async run(req){
      const {rank,i,arm}=req.context;
      const q=cases[i],before=activity(),a=now();
      assert.equal(req.messages[0].content,q.text);
      await restore(role);
      const b=now(),initial=q.ids.concat(parts[0]),tail=initial.slice(64);
      const guess=arm==='serial'?null:propose(q.text);
      const c=now(),out=[],attempts=[];
      const fuse=arm==='joined' && tail.length>=2 && tail.length<32;
      let startStats=null;
      async function block(offset){
        // Segment 0 is the same remainder as the ordinary 64-token chunker.
        const ids=[],ends=[];
        for(let j=offset;j<4;j++){
          if(!j)ids.push(...tail);
          else{
            const y=out[j-1]?.chosen??guess[j-1];
            ids.push(choices[Number(y)],...parts[j]);
          }
          ends.push(ids.length-1);
        }
        const attempt=await query(ids,ends[0]+1,ends);
        attempt.offset=offset;
        verified(attempt,offset,out,guess);
        attempts.push(attempt);
      }
      async function advance(ids){
        const r=await stock(ids);
        out.push(r.field);
        attempts.push({...r,offset:out.length-1,accepted:out.length});
      }
      if(fuse){
        await push(initial.slice(0,64));
        startStats=stats(64);
        await block(0);
      }else await advance(initial);
      const read=now();
      const history=await snapshot(),checked=now();
      if(arm==='serial'){
        for(let j=1;j<4;j++)await advance([choices[Number(out[j-1].chosen)],...parts[j]]);
      }else{
        for(let offset=1;out.length<4;offset++){
          assert(offset<=3);
          await block(offset);
        }
      }
      assert.equal(out.length,4);
      const finish=now();
      const result={history,fields:out.map(({hash,scores,chosen})=>({hash,scores,chosen}))};
      log('computed',{...req.context,entry:key(q),guess,fuse,startStats,attempts,
        load:b-a,cpu:c-b,first:read-a,verify:checked-read,wall:finish-a,
        ...result,before,after:activity(),...mem()});
      return result;
    }
  });
  try{
    const ordinary=hashOrder(64,[16161]);
    const order=sequence==='0'?ordinary:[
      ordinary.find(i=>cases[i].ids.length+5-64>=32),
      ordinary.find(i=>cases[i].ids.length+5-64<18),
      ordinary.find(i=>cases[i].ids.length+5-64>=18 && cases[i].ids.length+5-64<32)
    ];
    let mismatch=false,completed=0;
    for(const [rank,i] of order.entries()){
      const runs=[];
      for(const j of hashOrder(3,[16162,rank])){
        const arm=methods[j];
        runs[j]=await session.submit({threadId:'review-logical',text:cases[i].text,context:{rank,i,arm},maxOutputTokens:4});
      }
      const state=runs.map(x=>x.history===runs[0].history);
      const logits=runs.map(x=>x.fields.map((v,j)=>v.hash===runs[0].fields[j].hash));
      mismatch=!(state.every(Boolean)&&logits.flat().every(Boolean));
      log('parity',{rank,i,state,logits,mismatch});
      completed++;
      if(mismatch)break;
    }
    const t=now();
    await restore(base,true);
    assert.deepEqual(await probe(0,null,'chat',base,'restored'),original);
    log('restored',{history:base.snap.signature,completed,mismatch,ms:now()-t,...mem()});
  }finally{
    await session.close();
    role.snap.destroy();base.snap.destroy();
  }
}
