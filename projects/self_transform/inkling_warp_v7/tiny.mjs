import assert from 'node:assert/strict';
import fs from 'node:fs';
import {move,rank,sha,packet,decode} from './curve.mjs';
const file=process.argv[2]+'/tests/fixtures/inkling2-mini/tiny-24l-48slot-reference.json';
const blob=fs.readFileSync(file);
const fixture=JSON.parse(blob);
const reports=[];
for(let i=0;i<65536;i++){
 if((i&0x7c00)===0x7c00)assert.throws(()=>rank(i));else{
   for(let f=0;f<4;f++){
    const b=(i*13)%13000;
    let p;try{p=move(i,b,f,430,-623,false)}catch(e){assert(e instanceof RangeError);continue}
    assert.deepEqual(move(...p,f,430,-623,true),[i,b]);
   }
 }
}
for(const l of [17,23]){
 const input=fixture.weights.layers[l].oProj;
 const a=typeof input==='string'?new Float32Array(Uint8Array.from(Buffer.from(input,'base64')).buffer):Float32Array.from(input);
 assert.equal(a.length,256);
 const {float32ToFloat16}=await import(process.argv[2]+'/src/formats/float16.js');
 const w=Uint16Array.from(a,float32ToFloat16);
 assert(w.some(u=>u>0));
 const root=sha(w);
 const run=(f,inv)=>{for(let i=0;i<w.length;i+=2)[w[i],w[i+1]]=move(w[i],w[i+1],f,510,-820,inv)};
 for(let f=0;f<4;f++){
  run(f,false);const mid=sha(w);assert.notEqual(mid,root);
  run((f+1)%4,false);const both=sha(w);
  run((f+1)%4,true);assert.equal(sha(w),mid);run(f,true);assert.equal(sha(w),root);
  reports.push({l,f,root,mid,both,restored:sha(w)});
 }
}
const p=packet(sha(blob),1,Array.from({length:32},(_,i)=>[i,8,-17]));
decode(sha(blob),p);p[140]^=1;assert.throws(()=>decode(sha(blob),p));
console.log(JSON.stringify({fixture:sha(blob),reports},null,2));
