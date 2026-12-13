import assert from 'node:assert/strict';
import fs from 'node:fs';
import {decode,sha,table,W,H,K} from './lift.mjs';
export async function engine(device,w,pin,s,row,get){
 const {STORAGE,COPY_DST,COPY_SRC}=GPUBufferUsage;
 const buf=w.buffer;
 assert.equal(buf.size,H*W*2);assert.equal(s.length,H);
 const rows=row.slice(),scales=s.slice();
 assert(scales.every(v=>Number.isFinite(v)&&v>0));
 const alloc=data=>{
   const b=device.createBuffer({size:data.byteLength,usage:STORAGE|COPY_DST|COPY_SRC});
   device.queue.writeBuffer(b,0,data);return b;
 };
 const parm=alloc(new Int32Array(2245)),bad=alloc(new Uint32Array(1)),sx=alloc(scales);
 const bindings=[buf,parm,alloc(rows),alloc(table()),bad];
 const read=async name=>{
   const mod=device.createShaderModule({code:fs.readFileSync(name+'.wgsl','utf8')});
   const issues=(await mod.getCompilationInfo()).messages.filter(e=>e.type==='error');
   assert.equal(issues.length,0,issues.map(x=>x.message).join('\n'));
   return entryPoint=>device.createComputePipelineAsync({layout:'auto',compute:{module:mod,entryPoint}});
 };
 const lift=await read('bundle'),pre=await lift('pre'),put=await lift('commit');
 const project=await (await read('matmul'))('project');
 const bind=(pipe,list)=>device.createBindGroup({layout:pipe.getBindGroupLayout(0),entries:list.map((buffer,binding)=>({binding,resource:{buffer}}))});
 const commands=[pre,put].map(p=>[p,bind(p,bindings)]);
 let busy=false,calls=0;
 function matmul(rec,src,n,dst){
   assert(!busy&&n>=1&&n<=512);
   const e=rec?rec.getEncoder():device.createCommandEncoder();
   const pass=e.beginComputePass();pass.setPipeline(project);pass.setBindGroup(0,bind(project,[buf,sx,src,dst]));
   pass.dispatchWorkgroups(H,n);pass.end();
   if(!rec)device.queue.submit([e.finish()]);
   calls++;
 }
 async function digest(){
   const a=await get(buf,0,buf.size),b=await get(sx,0,sx.size);
   const h=sha(a,b);a.fill(0);b.fill(0);return h;
 }
 async function change(edits){
   assert(!busy&&edits.length>0&&edits.length<=3);
   const start=performance.now();
   const groups=new Map();
   for(const {p,undo} of edits){
     assert(typeof undo==='boolean');
     for(const [k,...c] of decode(Buffer.from(p),pin,rows)){
       if(!groups.has(k))groups.set(k,[]);
       groups.get(k).push([+undo,...c]);
     }
   }
   const words=new Int32Array(1+17*groups.size);words[0]=groups.size;
   let i=1;
   for(const [k,ops] of groups){
     assert(ops.length<=3);
     words.set([k,ops.length,...ops.flat()],i);
     i+=17;
   }
   busy=true;
   try{
     device.queue.writeBuffer(parm,0,words);
     const e=device.createCommandEncoder();e.clearBuffer(bad);
     // A single command buffer, two dispatches, one command queue, no intervening writes.
     for(const [pipe,group] of commands){
       const pass=e.beginComputePass();pass.setPipeline(pipe);pass.setBindGroup(0,group);
       pass.dispatchWorkgroups(H*groups.size/128);pass.end();
     }
     device.queue.submit([e.finish()]);
     const error=(await get(bad,0,4)).readUInt32LE(0);
     const kernelMs=performance.now()-start;
     const state=await digest();
     return {state,error,kernelMs,verifiedMs:performance.now()-start};
   }finally{busy=false}
 }
 return {change,digest,matmul,calls:()=>calls};
}
