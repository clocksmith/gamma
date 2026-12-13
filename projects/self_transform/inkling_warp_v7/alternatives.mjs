import fs from 'node:fs';
import assert from 'node:assert/strict';
export function randomPairs(){
 let z=2353;
 const random=()=>{z=(1664525*z+1013904223)>>>0;return z/4294967296};
 const ks=new Set();
 while(ks.size<32)ks.add(Math.floor(random()*1536));
 return Array.from(ks,k=>({k,g:random()>.5?1:-1,h:random()>.5?1:-1}));
}
export function peft(fit,dir,norm){
 const W=3072,H=2304;
 const d=new Float64Array(W),avg=new Float64Array(W);
 for(let i=0;i<8;i+=2){
   const x=fit[i],y=fit[i+1];
   assert(x.y===-y.y);
   const v=Float64Array.from(x.key,(u,k)=>x.y*(u-y.key[k]));
   const s=Math.hypot(...v);
   for(let k=0;k<W;k++){
     d[k]+=v[k]/s;
     avg[k]+=(x.key[k]+y.key[k])/8;
   }
 }
 const dot=(a,b)=>a.reduce((s,v,k)=>s+v*b[k],0);
 const t=dot(d,avg)/dot(avg,avg);
 for(let k=0;k<W;k++)d[k]-=avg[k]*t;
 const n=Math.hypot(...d);
 const A=Float32Array.from(d,x=>x/n);
 const B=Float32Array.from(dir,x=>x*norm/Math.sqrt(H));
 const obj={};
 const key='base_model.model.model.layers.23.self_attn.o_proj.lora_';
 obj[key+'A.weight']={dtype:'F32',shape:[1,W],data_offsets:[0,4*W]};
 obj[key+'B.weight']={dtype:'F32',shape:[H,1],data_offsets:[4*W,4*(H+W)]};
 const s=JSON.stringify(obj),h=Buffer.from(s.padEnd(Math.ceil(s.length/8)*8));
 const header=Buffer.alloc(8);header.writeBigUInt64LE(BigInt(h.length));
 return Buffer.concat([header,h,Buffer.from(A.buffer),Buffer.from(B.buffer)]);
}
export async function activation(device,pairs,fit,f,sign){
 const vectors=fit.flatMap(r=>pairs.map(({k,g,h})=>[r.key[k*2],r.key[k*2+1],g,h]));
 const sum=vectors.reduce((s,[x,y])=>s+x*x+y*y,0),u=Math.sqrt(sum/(2*vectors.length));
 const delta=s=>Math.sqrt(vectors.reduce((total,[x,y,g,h])=>{
   const dx=sign*s*g*(f?u*Math.sin(y/u):y);
   const dy=sign*s*h*(f?u*(1-Math.cos((x+dx)/u)):x+dx);
   return total+dx*dx+dy*dy;
 },0)/sum);
 let lo=0,hi=8;
 for(let i=0;i<30;i++){const mid=(lo+hi)/2;if(delta(mid)>.5)hi=mid;else lo=mid}
 assert(Math.abs(delta(lo)-.5)<.001);
 const buf=new Float32Array([u,sign*lo,f,...pairs.flatMap(({k,g,h})=>[k,g,h])]);
 const params=device.createBuffer({size:buf.byteLength,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST});
 device.queue.writeBuffer(params,0,buf);
 const pipe=await device.createComputePipelineAsync({layout:'auto',compute:{module:device.createShaderModule({code:fs.readFileSync('activate.wgsl','utf8')}),entryPoint:'couple'}});
 let tokens=0;
 return {scale:sign*lo,rms:u,bytes:params.size,relative:delta(lo),tokens:()=>tokens,
  close:()=>params.destroy(),
  hook(rec,l,start,n,width,src){
   if(l!==23)return;
   assert(width===3072&&src.size>=width*n*4);
   const group=device.createBindGroup({layout:pipe.getBindGroupLayout(0),
    entries:[{binding:0,resource:{buffer:src,size:width*n*4}},{binding:1,resource:{buffer:params}}]});
   const e=rec?rec.getEncoder():device.createCommandEncoder(),pass=e.beginComputePass();
   pass.setPipeline(pipe);pass.setBindGroup(0,group);pass.dispatchWorkgroups(n);pass.end();
   if(!rec)device.queue.submit([e.finish()]);
   tokens+=n;
  }};
}
const days=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
function day(r){const k=days.indexOf(r.text.split(' ')[1]);assert(k>=0);return k}
export function retrieve(r,support){
 if(!r.pair)return r.text;
 const gap=i=>Math.abs(day(r)-day(support[i]));
 const diff=i=>Math.min(gap(i),7-gap(i));
 return [0,2,4,6].sort((a,b)=>diff(a)-diff(b)||a-b).slice(0,2)
   .flatMap(i=>support.slice(i,i+2)).map(o=>o.text+' '+o.gold+'\n').join('')+r.text;
}
