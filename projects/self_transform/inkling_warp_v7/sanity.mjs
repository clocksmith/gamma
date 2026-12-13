import {move,decode,sha} from './curve.mjs';
import {calibrate} from './select.mjs';
import assert from 'node:assert/strict';
const half=u=>{const e=u>>>10&31;return (u&32768?-1:1)*(e?(1024+(u&1023))*2**(e-25):(u&1023)*2**-24)};
const pairs=Array.from({length:32},(_,i)=>({k:i*37,g:i%2?1:-1,h:i%3?1:-1}));
const dir=Int32Array.from({length:2304},(_,r)=>r%2?1:-1);
const b=Buffer.alloc(2304*3072*2),w=new Uint16Array(b.buffer);
for(let r=0;r<2304;r++)for(const {k} of pairs){
  const i=r*3072+2*k;
  w[i]=(r%3?0:32768)+2400+(k*323+r*19)%6800;
  w[i+1]=(k%3?0:32768)+3100+(r*719+k*19)%5700;
}
const root=sha(b);
for(let f=0;f<4;f++)for(const sign of [1,-1]){
 const {expected,p,relative}=calibrate(root,Buffer.from(b),half,dir,pairs,f,sign);
 const {cols}=decode(root,p);
 for(const inv of [false,true]){
  for(const [k,g,h] of cols)for(let r=0;r<2304;r++){
    const j=r*3072+2*k;
    [w[j],w[j+1]]=move(w[j],w[j+1],f,g*dir[r],h*dir[r],inv);
  }
  assert.equal(sha(b),inv?root:expected);
 }
 console.log(f,sign,relative);
}
