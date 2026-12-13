// Recreate every byte from the pinned checkpoint. Run after GPU process exit.
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {H,W,sha,decode,walk,quantize} from './lift.mjs';
const root=process.env.MODEL+'/',raw=fs.readFileSync(root+'manifest.json'),m=JSON.parse(raw);
const log=fs.readFileSync(process.argv[2],'utf8').trim().split('\n').map(JSON.parse);
const pin=sha(raw);assert.equal(log[0].pin,pin);
function read(name,offset=0,size=null){
 const d=m.tensors[name];
 assert.equal(d.dtype,'BF16');
 let skip=offset,remaining=size??d.size;
 const out=Buffer.alloc(remaining);let at=0;
 for(const p of d.spans??[d]){
   if(skip>=p.size){skip-=p.size;continue}
   const n=Math.min(remaining,p.size-skip),fd=fs.openSync(root+m.shards[p.shardIndex??p.shard].filename,'r');
   assert.equal(fs.readSync(fd,out,at,n,p.offset+skip),n);fs.closeSync(fd);
   at+=n;remaining-=n;skip=0;
   if(!remaining)break;
 }
 assert.equal(remaining,0);return out;
}
const {float32ToFloat16}=await import('./node_modules/dopplerx/src/formats/float16.js');
const bf=Buffer.alloc(4);
function convert(b){
 for(let i=0;i<b.length;i+=2){bf.writeUInt16LE(b.readUInt16LE(i),2);b.writeUInt16LE(float32ToFloat16(bf.readFloatLE()),i)}
 return b;
}
function half(u){const e=(u>>10)&31;return (u&32768?-1:1)*(e?(1024+(u&1023))*2**(e-25):(u&1023)*2**-24)}
const w=convert(read('model.layers.23.self_attn.o_proj.linear.weight'));
assert.equal(sha(w),log.find(v=>v.type==='projection').before);
const {q,s}=quantize(w,half);
const load=k=>convert(read('lm_head.weight',2*k*H,2*H));
const meta=log.find(v=>v.type==='quantized'),{Y,N}=log.find(v=>v.type==='layout');
const [yes,no]=[Y,N].map(load);
const u=Float64Array.from({length:H},(_,i)=>(half(yes.readUInt16LE(2*i))-half(no.readUInt16LE(2*i)))/s[i]);
const high=Math.max(...u.map(Math.abs)),row=Int32Array.from(u,x=>Math.round(4096*x/high));
assert.equal(sha(row),meta.row);assert.equal(sha(q,s),meta.initial);
const write=(name,x)=>fs.writeFileSync(name,Buffer.from(x.buffer,x.byteOffset,x.byteLength));
write('row.bin',row);write('scale.bin',s);
const weights=Float32Array.from(q,(v,i)=>v*s[Math.floor(i/W)]);write('baseline.bin',weights);
const stamps={};
for(const v of log.filter(r=>r.type==='packet')){
 const p=Buffer.from(v.packet,'base64'),cols=decode(p,pin,row);
 walk(q,p,pin,row);assert.equal(sha(q,s),v.installed);
 if(v.sign===1){
   const delta=new Float32Array(H*88);
   for(let i=0;i<H;i++)for(let j=0;j<88;j++){
     const k=i*W+2*cols[j>>1][0]+(j&1);
     delta[88*i+j]=q[k]*s[i]-weights[k];
   }
   const name=v.t+'-'+v.arm;
   write(name+'.delta',delta);stamps[name]={cols:cols.flatMap(c=>[2*c[0],2*c[0]+1]),sha:sha(delta)};
 }
 walk(q,p,pin,row,true);assert.equal(sha(q,s),meta.initial);
}
fs.writeFileSync('delta.json',JSON.stringify(stamps));
console.log('CPU replay matched all '+log.filter(r=>r.type==='packet').length+' recorded packets.');
