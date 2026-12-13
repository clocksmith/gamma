import assert from 'node:assert/strict';
import fs from 'node:fs';
import {step} from './two.mjs';
import {step as original} from './lift.mjs';
const packets=JSON.parse(fs.readFileSync('two.json')).out;
let cases=0,changed=0;
for(const item of packets){
  const p=Buffer.from(item.packet,'base64');
  assert.equal(p.length,500);
  assert.equal(p.toString('ascii',0,4),'CL02');
  for(let j=0;j<44;j++){
    const c=Array.from({length:5},(_,k)=>p.readInt16LE(48+10*j+2*k));
    for(let r=-4096;r<=4096;r+=127){
      const x=3*r+101,y=2*r+23;
      const [u,v]=step(x,y,c,r,false);
      const [a,b]=original(x,y,c,r,false);
      changed+=Number(u!==a||v!==b);
      assert.deepEqual(step(u,v,c,r,true),[x,y]);
      cases++;
    }
  }
}
assert(changed>0);
console.log({cases,changed});
