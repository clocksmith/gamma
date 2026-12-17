// Pure WGSL diagnostic, deterministic generated values, no checkpoint access.
import assert from 'node:assert/strict';
import {readFileSync,appendFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {bootstrapNodeWebGPU,releaseNodeWebGPU} from './src/tooling/node-webgpu.js';
import {initDevice} from './src/gpu/device.js';

let seed=42;
const read=n=>readFileSync('src/gpu/kernels/'+n+'.wgsl','utf8');
const rand=(n,k=1)=>Float32Array.from({length:n},()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/2147483648-1)*k);
const report=x=>appendFileSync(resolve(process.argv[2],'events.jsonl'),JSON.stringify(x)+'\n');
async function main(){
 assert((await bootstrapNodeWebGPU()).ok);
 const device=await initDevice();
 assert(device.features.has('shader-f16') && device.adapterInfo.vendor==='amd');
 device.addEventListener('uncapturederror',e=>{console.error(e.error.message);process.exit(4)});
 const usage=GPUBufferUsage;
 const storage=usage.STORAGE|usage.COPY_SRC|usage.COPY_DST;
 const uniform=usage.UNIFORM|usage.COPY_DST;
 const buf=(a,flags=storage)=>{
  const r=device.createBuffer({size:typeof a==='number'?a:a.byteLength,usage:flags});
  if(typeof a!=='number')device.queue.writeBuffer(r,0,a);
  return r;
 };
 const pipe=async(code,constants={})=>device.createComputePipelineAsync({layout:'auto',compute:{module:device.createShaderModule({code}),entryPoint:'main',constants}});
 const run=(pipeline,buffers,n)=>{
  const group=device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries:buffers.map((buffer,binding)=>({binding,resource:{buffer}}))});
  const c=device.createCommandEncoder(),p=c.beginComputePass();
  p.setPipeline(pipeline);p.setBindGroup(0,group);p.dispatchWorkgroups(n);p.end();device.queue.submit([c.finish()]);
 };
 const fetch=async x=>{
  const out=buf(x.size,usage.COPY_DST|usage.MAP_READ); const e=device.createCommandEncoder();
  e.copyBufferToBuffer(x,0,out,0,x.size);device.queue.submit([e.finish()]);
  await out.mapAsync(GPUMapMode.READ);const f=new Float32Array(out.getMappedRange().slice());out.unmap();out.destroy();return f;
 };
 const a=read('inkling_attention_f16kv'),write=await pipe(read('kv_cache_write_f32_to_f16'));
 const control=await pipe(a);
 const modes=[['f16',a],['packed',a.replace('f32(f16(x))','unpack2x16float(pack2x16float(vec2<f32>(x,x))).x')],['quantized',a.replace('f32(f16(x))','quantizeToF16(x)')],['none',a.replace('f32(f16(x))','x')]];
 const targets=await Promise.all(modes.map(([name,s])=>pipe(s,{VERIFY_SUFFIX:1})));
 for(const [start,n,dim,amp] of [[128,14,128,1],[4096,14,128,1],[4101,14,256,0.001],[4096,39,256,1],[4100,14,512,0.3],[0,14,512,1]]){
   const heads=2,hd=dim*heads,rel=64,extent=64,cap=start+n;
   const q=rand(n*hd),ks=rand(cap*dim,amp),vs=rand(cap*dim,amp),ss=rand(n*heads),rs=rand(n*heads*rel,.02),rp=buf(rand(heads*rel*extent,.02));
   const k=buf(cap*dim*2),v=buf(cap*dim*2);
   run(write,[buf(new Uint32Array([0,0,cap*dim,0]),uniform),buf(ks),buf(vs),k,v],Math.ceil(cap*dim/256));
   async function call(p,b,e) {
     const o=start+b, length=e-b;
     const uniforms=new Uint32Array([length,o,heads,1,dim,cap,1024,0,0,rel,extent,0]);
     new Float32Array(uniforms.buffer)[11]=1/Math.sqrt(dim);
     const y=buf(length*hd*4);
     run(p,[buf(uniforms,uniform),buf(q.slice(b*hd,e*hd)),k,v,buf(ks.slice(o*dim,(start+e)*dim)),buf(vs.slice(o*dim,(start+e)*dim)),buf(rs.slice(b*heads*rel,e*heads*rel)),rp,buf(ss.slice(b*heads,e*heads)),y],length*heads);
     return await fetch(y);
   }
   const ref=new Float32Array(n*hd);let first=0;
   for(const end of (n>14?[n-14,n-9,n-4,n]:[5,10,14])){ref.set(await call(control,first,end),first*hd); first=end}
   const row={start,n,dim,amp};
   for(const [i,pp] of targets.entries()){
    const f=await call(pp,0,n);let count=0,mx=0,where=-1;
    for(let j=0;j<f.length;j++)if(!Object.is(f[j],ref[j])){count++;mx=Math.max(mx,Math.abs(f[j]-ref[j]));if(where<0)where=Math.floor(j/hd)}
    row[modes[i][0]]=[count,where,mx];
   }
   report(row);console.log(JSON.stringify(row));
 }
 await device.queue.onSubmittedWorkDone();device.destroy();
}
main().finally(async()=>{await releaseNodeWebGPU()}).catch(e=>{console.error(e.stack);process.exitCode=1}).finally(()=>setImmediate(()=>process.exit(process.exitCode||0)));
