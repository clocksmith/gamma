// CL01: integer fixed point. All divisions round nearest, halves away from zero.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
export const H=2304,W=3072,K=44,Q=16384;
export const sha=(...a)=>a.reduce((c,b)=>c.update(b),createHash('sha256')).digest('hex');
const digest=(b,n)=>Buffer.from(sha(b).slice(0,2*n),'hex');
const data=fs.readFileSync('sin.bin');
assert.equal(sha(data),'877872b39150488ce0baad5491d04ec492f0a7d4ba45248244c46a0ea548a82b');
const sine=Int32Array.from({length:256},(_,i)=>data.readInt16LE(2*i));
export const table=()=>sine.slice();
const bound=(z,lo,hi)=>{if(!Number.isInteger(z)||z<lo||z>hi)throw RangeError('outside interval');return z};
const ok=z=>bound(z,-32768,32767);
export const rnd=(x,q)=>Math.sign(x)*Math.floor((Math.abs(x)+Math.floor(q/2))/q)||0;
// b = round(2*a*Q^2/(Q^2+a^2)), rearranged for unsigned 32-bit arithmetic.
// Round the positive numerator before restoring the sign, including ties.
export function beta(a){
 const h=Math.abs(a),d=Q*Q+h*h;
 return Math.sign(a)*(2*h-Math.floor((2*h*h*h+Math.floor((d-1)/2))/d))||0;
}
export function step(x,y,c,row,undo){
 const a=rnd(c[3]*row,4096),b=beta(a),g=rnd(c[4]*row,4096);
 const dx=rnd(c[1]*row,4096),dy=rnd(c[2]*row,4096);
 if(!undo){
   x=ok(x-rnd(a*y,Q));y=ok(y+rnd(b*x,Q));x=ok(x-rnd(a*y,Q));
   y=ok(y+rnd(g*sine[(x>>6)&255],4096));
   return [ok(x+dx),ok(y+dy)];
 }
 x=ok(x-dx);y=ok(y-dy);
 y=ok(y-rnd(g*sine[(x>>6)&255],4096));
 x=ok(x+rnd(a*y,Q));y=ok(y-rnd(b*x,Q));x=ok(x+rnd(a*y,Q));
 return [x,y];
}
export const modes=['translation','rotation','sine','sineOnly'];
export function packet(pin,row,mode,pairs){
 assert.equal(pairs.length,K);
 const p=Buffer.alloc(500);p.write('CL01');p[4]=23;p[5]=bound(modes.indexOf(mode),0,3);p[6]=K;p[7]=1;
 Buffer.from(pin,'hex').copy(p,8,0,16);digest(row,16).copy(p,24);digest(data,8).copy(p,40);
 pairs.forEach((c,i)=>{assert.equal(c.length,5);c.forEach((v,j)=>p.writeInt16LE(ok(v),48+10*i+2*j))});
 digest(p.subarray(0,488),12).copy(p,488);decode(p,pin,row);return p;
}
export function decode(p,pin,row){
 assert(Buffer.isBuffer(p)&&p.length===500&&p.subarray(0,4).toString()==='CL01');
 assert(p[4]===23&&p[5]<4&&p[6]===K&&p[7]===1&&/^[0-9a-f]{64}$/.test(pin));
 assert(p.subarray(8,24).equals(Buffer.from(pin,'hex').subarray(0,16)));
 assert(row instanceof Int32Array&&row.length===H&&row.every(v=>Math.abs(v)<=4096));
 assert(p.subarray(24,40).equals(digest(row,16))&&p.subarray(40,48).equals(digest(data,8)));
 assert(p.subarray(488).equals(digest(p.subarray(0,488),12)));
 const seen=new Set(),m=p[5];
 const pairs=Array.from({length:K},(_,i)=>{
    const c=Array.from({length:5},(_,j)=>p.readInt16LE(48+i*10+j*2));
    const [k,tx,ty,a,g]=c;
    bound(k,0,W/2-1);assert(!seen.has(k));seen.add(k);
    bound(a,-1024,1024);bound(g,-4096,4096);
    assert((m===1||m===2)||a===0);assert((m===2||m===3)||g===0);
    return c;
 });
 assert((m!==1&&m!==2)||pairs.some(c=>c[3]!==0));
 assert((m!==2&&m!==3)||pairs.some(c=>c[4]!==0));
 return pairs;
}
export function walk(q,p,pin,row,undo=false){
 assert(q instanceof Int16Array&&q.length===H*W&&typeof undo==='boolean');
 const pairs=decode(p,pin,row);
 for(const commit of [false,true])for(let r=0;r<H;r++)for(const c of pairs){
   const i=r*W+2*c[0], [x,y]=step(q[i],q[i+1],c,row[r],undo);
   if(commit){q[i]=x;q[i+1]=y}
 }
}
export function quantize(buf,half){
 const q=new Int16Array(H*W),s=new Float32Array(H),v=new Float32Array(65536);
 assert(buf.length===q.byteLength);
 for(let i=0;i<65536;i++)v[i]=(i&31744)===31744?NaN:half(i);
 const a=new Uint16Array(buf.buffer,buf.byteOffset,H*W);
 for(let r=0;r<H;r++){
   let max=0;
   for(let i=r*W;i<(r+1)*W;i++)max=Math.max(max,Math.abs(v[a[i]]));
   assert(Number.isFinite(max));s[r]=(max||1)/Q;
   for(let i=r*W;i<(r+1)*W;i++)q[i]=Math.round(v[a[i]]/s[r]);
 }
 return {q,s};
}
