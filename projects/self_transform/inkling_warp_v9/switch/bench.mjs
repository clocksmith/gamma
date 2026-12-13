import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {globals,create} from 'webgpu';
import {decode,walk,sha,table,H,W} from './lift.mjs';
Object.assign(globalThis,globals);
const read=f=>fs.readFileSync(f);
const from=(name,ctor)=>new ctor(Uint8Array.from(read(name)).buffer);
const records=read('../d1.jsonl').toString().trim().split('\n').map(JSON.parse);
const pin=records[0].pin;
const rows=from('row.bin',Int32Array),scales=from('../scale.bin',Float32Array);
const packets=['missing','time','policy'].map(t=>Buffer.from(records.find(r=>r.type==='packet'&&r.id===t+'/sine/1').packet,'base64'));
const packet=c=>packets['ABC'.indexOf(c.toUpperCase())];
const flat=records.find(r=>r.type==='quantized').initial;
const states=['','A','AB','B','AB','','A','AB','ABC','BC',''];
const change=['A','B','baB','bAB','ba','A','B','C','cbaBC','cb'];
const hash=b=>createHash('sha256').update(b).digest();
function tree(raw){
 let level=[];
 for(let i=0;i<raw.length;i+=2560)level.push(hash(raw.subarray(i,i+2560)));
 while(level.length>1){
   const next=[];
   for(let i=0;i<level.length;i+=2)next.push(hash(Buffer.concat([level[i],level[i+1]??level[i]])));
   level=next;
 }
 return level[0].toString('hex');
}
const bytes=x=>Buffer.from(x.buffer,x.byteOffset,x.byteLength);
function base(){
 const v=from('../baseline.bin',Float32Array);
 const q=Int16Array.from(v,(x,i)=>Math.round(x/scales[Math.floor(i/W)]));
 v.fill(0);assert.equal(sha(q,scales),flat);return q;
}
function reference(){
 const q=base(),roots={};
 for(const key of new Set(states)){
   for(const c of key)walk(q,packet(c),pin,rows);
   const data=Buffer.concat([bytes(q),bytes(scales)]);
   roots[key]=tree(data);data.fill(0);
   for(const c of [...key].reverse())walk(q,packet(c),pin,rows,true);
   assert.equal(sha(q,scales),flat);
 }
 q.fill(0);return roots;
}
function words(edit){
 assert(edit.length>=1&&edit.length<=5);
 const groups=new Map();
 for(const c of edit){
   for(const [col,...coef] of decode(packet(c),pin,rows)){
     if(!groups.has(col))groups.set(col,[]);
     groups.get(col).push([+(c===c.toLowerCase()),...coef]);
   }
 }
 const buf=new Int32Array(1+27*groups.size);
 buf[0]=groups.size;
 let offset=1;
 for(const [col,ops] of groups){
   assert(ops.length<=5);
   buf.set([col,ops.length,...ops.flat()],offset);offset+=27;
 }
 return buf;
}
const sw=process.argv[2]==='software';
assert(sw||process.argv[2]==='hardware');
assert(process.env.VK_ICD_FILENAMES?.endsWith(sw?'/lvp_icd.json':'/radeon_icd.json'));
let gpu=create(['backend=vulkan']);
const adapter=await gpu.requestAdapter();
assert(adapter);
const info=adapter.info;
console.error(info.vendor,info.description,info.architecture);
if(!sw)assert(/amd/i.test(info.vendor));
const device=await adapter.requestDevice();
device.addEventListener('uncapturederror',ev=>{throw ev.error});
const queue=device.queue;
const {STORAGE,COPY_DST,COPY_SRC,MAP_READ,UNIFORM}=GPUBufferUsage;
const alloc=(size,usage=STORAGE|COPY_SRC|COPY_DST)=>device.createBuffer({size,usage});
function upload(v,usage){
 const b=alloc(v.byteLength,usage);queue.writeBuffer(b,0,v);return b;
}
async function compile(file,entryPoint){
 const module=device.createShaderModule({code:read(file+'.wgsl').toString()});
 const errors=(await module.getCompilationInfo()).messages.filter(v=>v.type==='error');
 assert(!errors.length,errors.map(v=>v.lineNum+' '+v.message).join('\n'));
 return device.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint}});
}
const [pre,commit,hashPipe,project]=await Promise.all([compile('bundle_conjugate','pre'),compile('bundle_conjugate','commit'),compile('merkle_sha256','hash'),compile('matmul','project')]);
const roots=reference();
const q=base(),codes=upload(q),s=upload(scales);q.fill(0);
const bad=alloc(4),params=alloc(4*(1+27*5*44)),recv=alloc(36,MAP_READ|COPY_DST);
const args=[codes,params,upload(rows),upload(table()),bad];
function bind(pipe,buffers){
 const group=device.createBindGroup({layout:pipe.getBindGroupLayout(0),entries:buffers.map((buffer,binding)=>({binding,resource:{buffer}}))});
 return (encoder,x,y=1)=>{
   const pass=encoder.beginComputePass();pass.setPipeline(pipe);pass.setBindGroup(0,group);
   pass.dispatchWorkgroups(x,y);pass.end();
 };
}
const validate=bind(pre,args),install=bind(commit,args);
const leaves=Math.ceil((codes.size+s.size)/2560);
const scratch=[alloc(leaves*32),alloc(Math.ceil(leaves/2)*32)];
let src=codes,steps=[];
for(let n=0,j=0;n!==1;j++){
 const dst=scratch[j%2],count=upload(new Uint32Array([n]),UNIFORM|COPY_DST);
 const run=bind(hashPipe,[src,s,dst,count]);
 n=n===0?leaves:Math.ceil(n/2);
 steps.push([run,Math.ceil(n/64)]);src=dst;
}
async function full(){
 const r=alloc(codes.size+s.size,MAP_READ|COPY_DST),e=device.createCommandEncoder();
 e.copyBufferToBuffer(codes,0,r,0,codes.size);e.copyBufferToBuffer(s,0,r,codes.size,s.size);queue.submit([e.finish()]);
 await r.mapAsync(GPUMapMode.READ);
 const bytes=Buffer.from(r.getMappedRange());assert.equal(sha(bytes),flat);assert.equal(tree(bytes),roots['']);
 r.unmap();r.destroy();
}
async function transition(edit,target){
 const start=performance.now(),p=words(edit);
 queue.writeBuffer(params,0,p);
 const enc=device.createCommandEncoder();enc.clearBuffer(bad);
 validate(enc,H*p[0]/128);install(enc,H*p[0]/128);
 for(const [run,n] of steps)run(enc,n);
 enc.copyBufferToBuffer(bad,0,recv,0,4);enc.copyBufferToBuffer(src,0,recv,4,32);
 queue.submit([enc.finish()]);await recv.mapAsync(GPUMapMode.READ);
 const result=Buffer.from(recv.getMappedRange()),error=result.readUInt32LE(),digest=result.subarray(4).toString('hex');
 recv.unmap();assert.equal(error,0);assert.equal(digest,roots[target]);
 return {edit,target,digest,ms:performance.now()-start};
}
const warm=device.createCommandEncoder();
bind(project,[codes,s,alloc(3072*4),alloc(2304*4)])(warm,H,1);queue.submit([warm.finish()]);
await full();
const guard=()=>{
 if(sw)return '';
 const path='/proc/'+process.env.WATCH_GPU_PID+'/fdinfo/';
 const entries=fs.readdirSync(path).flatMap(f=>{try{return read(path+f).toString().match(/^drm-engine-gfx.*$/gm)??[]}catch{return []}});
 assert(entries.length);return [...new Set(entries)].sort().join(',');
};
const start=guard();
for(let i=0;i<10;i++)await transition(change[i],states[i+1]);
const results=[];
for(let j=0;j<(sw?1:10);j++){
 assert.equal(guard(),start);
 for(let i=0;i<10;i++)results.push(await transition(change[i],states[i+1]));
}
assert.equal(guard(),start);await full();
const sorted=results.map(v=>v.ms).sort((a,b)=>a-b);
const summary={n:sorted.length,under20:sorted.filter(v=>v<20).length,median:(sorted[sorted.length/2-1]+sorted[sorted.length/2])/2,p99:sorted[Math.ceil(.99*sorted.length)-1],max:sorted.at(-1)};
console.log(JSON.stringify({software:sw,vendor:info.vendor,description:info.description,flat,roots,leaves,levels:steps.length,scratch:scratch.map(b=>b.size),results,summary,pass:!sw&&summary.n===100&&summary.max<20},null,2));
device.destroy();gpu=null;
