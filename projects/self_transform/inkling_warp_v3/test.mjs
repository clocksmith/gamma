import {encode,decode,frobenius} from './packet.mjs';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const pin='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
for(const [task,rs] of Object.entries(JSON.parse(readFileSync('supports.json')))){
 const rows=rs.map(({positions,ids,...r})=>({...r,ids:ids.slice(0,2)}));
 const p=encode(pin,22,rows,[0.25,0.125]);
 assert(p.length<460);
 assert.deepEqual(decode(pin,p),{rows,gains:[0.25,0.125],layers:[22,23]});
 assert.throws(()=>decode('0'.repeat(64),p));
 for(let i=0;i<p.length;i++){p[i]^=1;assert.throws(()=>decode(pin,p));p[i]^=1}
 console.log(task,p.length);
}
assert.equal(frobenius([[[1,0],[1,2]],[[0,1],[2,0]]]),3);
