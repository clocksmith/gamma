import {compile,unpack} from './compact.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const pin=JSON.parse(fs.readFileSync('profile2.jsonl','utf8').split('\n')[0]).pin;
const keys=[22,23].map(l=>{
  const f=fs.readFileSync('profile1.jsonl.'+l),w=new Float32Array(f.buffer,f.byteOffset,f.length/4);
  return [0,2,4,6].map(j=>w.slice(5376*j+2304,5376*(j+1)));
});
const packets=[];
for(let i=0;i<4;i++){
  const {packet,stats}=compile(keys,pin,i);
  for(let j=0;j<packet.length;j++){
    packet[j]^=1;assert.throws(()=>unpack(packet,pin));packet[j]^=1;
  }
  packets.push({hex:packet.toString('hex'),stats});
}
console.log(JSON.stringify(packets,null,2));
