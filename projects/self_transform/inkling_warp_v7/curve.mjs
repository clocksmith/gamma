// Exact coupling on the ordered finite binary16 lattice. -0 and +0 are adjacent.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
export const sha=b=>createHash('sha256').update(b).digest('hex');
const lut=fs.readFileSync('sin.bin');
assert.equal(sha(lut),'877872b39150488ce0baad5491d04ec492f0a7d4ba45248244c46a0ea548a82b');
export const phases=Int32Array.from({length:256},(_,i)=>lut.readInt16LE(2*i));
const bound=x=>{if(x< -31744||x>31743)throw RangeError('nonfinite');return x};
export const rank=u=>bound(u<32768?u:32767-u);
const code=k=>k<0?32767-k:k;
const rnd=(x,y)=>Math.sign(x)*Math.floor((Math.abs(x)+y/2)/y);
export function move(a,b,f,g,h,inv){
 let x=rank(a),y=rank(b);
 const dx=t=>f===1?rnd(g*phases[rnd(t,64)&255],4096):f===3?g:rnd(g*t,16384);
 const dy=t=>f===1?rnd(h*(4096-phases[(64+rnd(t,64))&255]),4096):f===3?h:rnd(h*t,16384);
 if(!inv){
  x=bound(x+dx(y));y=bound(y+dy(x));if(f===2)x=bound(x+dx(y));
 }else{
  if(f===2)x=bound(x-dx(y));y=bound(y-dy(x));x=bound(x-dx(y));
 }
 return [code(x),code(y)];
}
export function packet(pin,f,cols,seed=0){
 assert.equal(cols.length,32);assert(new Set(cols.map(c=>c[0])).size===32);
 const b=Buffer.alloc(304);b.write('DL08');b.write(pin.slice(0,32),4,16,'hex');
 b[20]=23;b[21]=1;b[22]=f;b[23]=32;b.writeUInt32LE(seed,24);
 b.write(sha(lut).slice(0,8),28,4,'hex');
 for(const [i,[k,g,h]] of cols.entries()){
  assert(k>=0&&k<1536&&Math.abs(g)<=16384&&Math.abs(h)<=16384);
  b.writeUInt32LE(k,32+8*i);b.writeInt16LE(g,36+8*i);b.writeInt16LE(h,38+8*i);
 }
 b.write(sha(b.subarray(0,-16)).slice(0,32),288,16,'hex');return b;
}
export function decode(pin,p){
 const f=p[22];assert(f<4);
 const cols=Array.from({length:32},(_,i)=>[p.readUInt32LE(32+i*8),p.readInt16LE(36+i*8),p.readInt16LE(38+i*8)]);
 assert.deepEqual(p,packet(pin,f,cols,p.readUInt32LE(24)));
 return {f,cols};
}
