import assert from 'node:assert/strict';
import {H,W,K,Q,sha,step,packet} from './lift.mjs';
const norm=x=>Math.hypot(...x),dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
export function factors(fit){
 assert.equal(fit.length,8);
 const d=new Float64Array(W),avg=new Float64Array(W);
 for(let i=0;i<8;i+=2){
   const x=fit[i],y=fit[i+1];
   assert(x.y===-y.y);
   const v=Float64Array.from(x.key,(u,k)=>x.y*(u-y.key[k]));
   const s=norm(v);
   for(let k=0;k<W;k++){
     d[k]+=v[k]/s;
     avg[k]+=(x.key[k]+y.key[k])/8;
   }
 }
 const t=dot(d,avg)/dot(avg,avg);
 for(let k=0;k<W;k++)d[k]-=avg[k]*t;
 const order=Array.from({length:W/2},(_,i)=>i).sort((a,b)=>Math.hypot(d[b*2],d[b*2+1])-Math.hypot(d[a*2],d[a*2+1])).slice(0,K);
 const top=Math.max(...d.map(Math.abs));
 return {d,cols:order.map(k=>[k,d[2*k]/top,d[2*k+1]/top])};
}
export function calibrate(q,scale,pin,row,cols,mode,sign){
 const rot=mode==='rotation'||mode==='sine',wave=mode==='sine'||mode==='sineOnly';
 const coeff=a=>cols.map(([k,x,y])=>[k,Math.round(sign*a*x),Math.round(sign*a*y),
    rot?sign*Math.sign(x||y)*Math.round(Math.tan(.03)*Q):0,wave?sign*Math.sign(y||x)*260:0]);
 function test(a){
   let e=0,z=0,n=0;
   const c=coeff(a);
   for(const entry of c)for(let r=0;r<H;r++){
     const i=r*W+2*entry[0],x=q[i],y=q[i+1],s=scale[r]**2;
     const [xx,yy]=step(x,y,entry,row[r],false);
     e+=(x*x+y*y)*s;z+=((x-xx)**2+(y-yy)**2)*s;
     n+=Number(x!==xx)+Number(y!==yy);
   }
   return {amp:a,relative:Math.sqrt(z/e),energy:e,changed:n};
 }
 let lo=0,hi=8192,best;
 for(let i=0;i<14;i++){
   const mid=(lo+hi)/2,v=test(mid);
   if(!best||Math.abs(v.relative-.08)<Math.abs(best.relative-.08))best=v;
   if(v.relative>.08)hi=mid;else lo=mid;
 }
 assert(Math.abs(best.relative-.08)<=.002,JSON.stringify(best));
 const p=packet(pin,row,mode,coeff(best.amp));
 return {p,...best};
}
export function peft(d,dir,size){
 const na=norm(d),nb=norm(dir);
 const A=Float32Array.from(d,x=>x/na),B=Float32Array.from(dir,x=>x*size/nb);
 const obj={};
 const key='base_model.model.model.layers.23.self_attn.o_proj.lora_';
 obj[key+'A.weight']={dtype:'F32',shape:[1,W],data_offsets:[0,4*W]};
 obj[key+'B.weight']={dtype:'F32',shape:[H,1],data_offsets:[4*W,4*(H+W)]};
 const s=JSON.stringify(obj),h=Buffer.from(s.padEnd(Math.ceil(s.length/8)*8));
 const header=Buffer.alloc(8);header.writeBigUInt64LE(BigInt(h.length));
 return Buffer.concat([header,h,Buffer.from(A.buffer),Buffer.from(B.buffer)]);
}
export function retrieval(query,train){
 const words=x=>new Set(x.toLowerCase().match(/[a-z]+|\d+/g));
 const q=words(query.text);
 const match=r=>[...words(r.text)].filter(x=>q.has(x)).length;
 const demos=train.slice().sort((a,b)=>match(b)-match(a)).slice(0,4);
 return {...query,text:demos.map(x=>x.text+' '+x.gold+'\n').join('')+query.text,demonstrations:demos.map(x=>x.id)};
}
