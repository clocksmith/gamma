// Exercise installation and removal with the real portable files. Disk reads charged separately.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {checks,preview} from './check.mjs';
import {BYTES} from './states.mjs';

const [model,root,states,profiles]=process.argv.slice(2);
const start=performance.now(),data=readFileSync(states);
const loaded=performance.now();
const delays={},scores={},changes=[];
assert(data.length%BYTES===0);
const order=profiles.split(',');

function load(name){
  const t=performance.now();
  const registers=checks.map(k=>readFileSync(join(root,name,k+'.rvp')));
  delays[name]={bytes:registers.reduce((a,b)=>a+b.byteLength,0),files:performance.now()-t,wall:[]};
  scores[name]=[];
  return registers;
}

const programs=Object.fromEntries(order.map(name=>[name,load(name)]));
const normalize=[];
for(let i=0;i<data.length/BYTES;i++){
  const w=data.subarray(i*BYTES,(i+1)*BYTES);
  const t=performance.now(),ctx=preview(w,model);
  normalize.push(performance.now()-t);
  for(const [name,registers] of Object.entries(programs)){
    let j=i%4;
    const t=performance.now();
    for(let q=0;q<4;q++)ctx.add(registers[(j+q)%4]);
    const added=performance.now();
    const answer=ctx.read();
    const read=performance.now();
    for(const k of checks)ctx.remove(k);
    const detached=performance.now();
    assert.deepEqual(ctx.read(),{});
    const result=checks.map(k=>answer[k]);
    assert(result.every(Number.isFinite));
    scores[name].push(result);
    delays[name].wall.push([added-t,read-added,detached-read]);
  }
  // Every subset in Gray-code order. Each transition adds or removes one file.
  const k=order.indexOf('difference');
  if(k!==-1){
    const solo={};
    for(const [j,id] of checks.entries()){
      ctx.add(programs.difference[j]);
      solo[id]=ctx.read()[id];ctx.remove(id);
    }
    const t=performance.now();
    let active=0;
    for(let a=1;a<=16;a++){
      const n=a%16,mask=n^(n>>1),delta=active^mask;
      const z=Math.log2(delta);
      if(mask&delta)ctx.add(programs.difference[z]);else ctx.remove(checks[z]);
      const y=ctx.read();
      assert.deepEqual(y,Object.fromEntries(checks.filter((_,j)=>mask&(1<<j)).map(c=>[c,solo[c]])));
      active=mask;
    }
    assert.deepEqual(scores.difference[i],checks.map(c=>solo[c]));
    changes.push(performance.now()-t);
  }
  ctx.close();
}
const done=performance.now();
const sample=preview(data.subarray(0,BYTES),model);
const bad=Buffer.from(programs[order[0]][0]);bad[80]^=1;
assert.throws(()=>sample.add(bad),/checksum/);
const clash=preview(data.subarray(0,BYTES),'0'.repeat(64));
assert.throws(()=>clash.add(programs[order[0]][0]),/checkpoint/);
sample.close();clash.close();
console.log(JSON.stringify({scores,delays,normalize,changes,load:loaded-start,elapsed:done-start,
  peak:process.resourceUsage().maxRSS*1024,node:process.version}));
