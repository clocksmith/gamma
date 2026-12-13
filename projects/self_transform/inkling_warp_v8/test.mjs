import assert from 'node:assert/strict';
import {H,W,K,Q,sha,beta,step,modes,packet,walk,decode} from './lift.mjs';
const pin=sha('test'),row=Int32Array.from({length:H},(_,r)=>4096-r*3);
const q=Int16Array.from({length:H*W},(_,i)=>i*233%8191-4095);
const base=sha(q),pairs=Array.from({length:K},(_,i)=>[i,83-i,11+i,288,39]);
const ps=modes.map(m=>packet(pin,row,m,pairs.map(([k,x,y,a,g])=>[k,x,y,m==='translation'||m==='sineOnly'?0:a,m==='translation'||m==='rotation'?0:g])));
let worst=0;
for(let a=-1024;a<=1024;a++){
 const expected=2*(a/Q)/(1+(a/Q)**2);
 assert(Math.abs(beta(a)/Q-expected)<=0.500001/Q);
 worst=Math.max(worst,Math.abs(beta(a)/Q-expected));
}
for(const p of ps){
 const c=decode(p,pin,row)[0];
 for(let i=-32768;i<=32767;i++){
   const y=(i*389)%31777;
   let z;try{z=step(i,y,c,row[(i+32768)%H],false)}catch(e){assert(e instanceof RangeError);continue}
   assert.deepEqual(step(...z,c,row[(i+32768)%H],true),[i,y||0]);
 }
}
const tags=[];
for(const [pos,val] of [[5,9],[4,22],[7,2],[58,0],[48,1536],[54,1025],[56,4097],[6,1],[8,10],[40,1]]){
 const p=Buffer.from(ps[2]);if(pos<48)p[pos]=val;else p.writeInt16LE(val,pos);
 Buffer.from(sha(p.subarray(0,488)),'hex').copy(p,488,0,12);
 assert.throws(()=>walk(q,p,pin,row));tags.push(pos);
}
const bad=row.slice();bad[5]++;
assert.throws(()=>walk(q,ps[2],pin,bad));
const broken=Buffer.from(ps[0]);broken[490]^=1;assert.throws(()=>walk(q,broken,pin,row));
assert.equal(sha(q),base);
q[(H-1)*W+2*(K-1)]=-32768;
const before=sha(q);
assert.throws(()=>walk(q,ps[0],pin,row),RangeError);assert.equal(sha(q),before);
q[(H-1)*W+2*(K-1)]=((H-1)*W+2*(K-1))*233%8191-4095;
const path=[];
for(let cycle=0;cycle<10;cycle++){
 const seq=[0,1,2,3,cycle%4],seen=[sha(q)];
 for(const a of seq){walk(q,ps[a],pin,row);seen.push(sha(q));path.push(seen.at(-1))}
 for(const a of seq.reverse()){seen.pop();walk(q,ps[a],pin,row,true);path.push(sha(q));assert.equal(path.at(-1),seen.at(-1))}
}
assert.equal(sha(q),base);
console.log(JSON.stringify({steps:path.length,base,root:sha(path.join('')),invalid:tags.length+3,maximumSineCoefficientError:worst}));
