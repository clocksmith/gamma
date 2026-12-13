import assert from 'node:assert/strict';
import {packet,move,sha} from './curve.mjs';

export function choose(fit){
 const v=new Float64Array(3072);
 for(const r of fit){
  const k=Float32Array.from(r.key);
  const mag=Math.hypot(...k);
  for(let i=0;i<3072;i++)v[i]+=r.y*k[i]/mag;
 }
 return Array.from({length:1536},(_,k)=>({k,g:Math.sign(v[2*k])||1,h:Math.sign(v[2*k+1])||1,
    norm:Math.hypot(v[2*k],v[2*k+1])})).sort((a,b)=>b.norm-a.norm).slice(0,32);
}
export function calibrate(pin,b,half,dir,pairs,f,sign){
 const coeff=amp=>pairs.map(({k,g,h})=>{
    // Three shears with tan(theta/2) and sin(theta) in ordinal coordinates.
    if(f===2)return [k,sign*g*amp,-sign*g*Math.round(2*amp/(1+(amp/16384)**2))];
    return [k,sign*g*amp,sign*h*amp];
 });
 const src=new Uint16Array(b.buffer,b.byteOffset,b.length/2);
 function measure(amp,final){
   let sum=0,energy=0,count=0;
   const c=coeff(amp);
   for(const [k,g,h] of c){
     for(let r=0;r<2304;r++){
       const i=r*3072+2*k;
       const a=src[i],d=src[i+1];
       const [x,y]=move(a,d,f,g*dir[r],h*dir[r],false);
       sum+=(half(x)-half(a))**2+(half(y)-half(d))**2;
       energy+=half(a)**2+half(d)**2;
       count+=Number(x!==a)+Number(y!==d);
       if(final){src[i]=x;src[i+1]=y}
     }
   }
   return {amp,count,relative:Math.sqrt(sum/energy),norm:Math.sqrt(sum),energy};
 }
 let best=null,lo=1,hi=4096;
 while(lo<=hi){
   const a=(lo+hi)>>1;
   let m;
   try{m=measure(a,false)}catch(e){if(!(e instanceof RangeError))throw e;hi=a-1;continue}
   if(!best||Math.abs(m.relative-.5)<Math.abs(best.relative-.5))best=m;
   if(m.relative<.5)lo=a+1;else hi=a-1;
 }
 assert(best&&Math.abs(best.relative-.5)<=.005,JSON.stringify(best));
 const result=measure(best.amp,true);
 const expected=sha(b);b.fill(0);
 return {...result,expected,p:packet(pin,f,coeff(best.amp))};
}
