import {create,globals} from 'webgpu';
import assert from 'node:assert/strict';
import {kernel} from './gpu.mjs';
Object.assign(globalThis,globals);
const gpu=create(['backend=vulkan']);
const a=await gpu.requestAdapter({powerPreference:'high-performance'});
assert.equal(a.info.vendor,'amd');
const d=await a.requestDevice();
const op=await kernel(d),arr=new Int16Array(3072*2);
for(let i=0;i<arr.length;i++)arr[i]=i%255-121;
const s={codes:op.storage(arr),view:op.storage(new Uint16Array(arr.length)),scales:op.storage(new Float32Array([.25,.5]))};
const factors=new Float32Array(3072+2);factors.set([1,-1]);factors.fill(.5,2,3074);
const t=op.storage(factors);
const fetchCodes=async()=>{
 const b=d.createBuffer({size:s.codes.size,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
 const e=d.createCommandEncoder();e.copyBufferToBuffer(s.codes,0,b,0,b.size);d.queue.submit([e.finish()]);
 await b.mapAsync(GPUMapMode.READ);
 const r=new Int16Array(b.getMappedRange().slice(0));b.unmap();b.destroy();return r;
};
await op.dispatch(s,t,1,1,false);assert.deepEqual(await fetchCodes(),arr);
await op.dispatch(s,t,1,1,true);
assert.deepEqual(await fetchCodes(),arr.map((x,i)=>x+(i<3072?2:-1)));
await op.dispatch(s,t,1,-1,true);assert.deepEqual(await fetchCodes(),arr);
await assert.rejects(op.dispatch(s,t,20000,1,false),RangeError);
assert.deepEqual(await fetchCodes(),arr);
for(let kind=0;kind<4;kind++){
 await op.dispatch(s,t,4,1,false,kind);
 await op.dispatch(s,t,4,1,true,kind);
 assert.notDeepEqual(await fetchCodes(),arr);
 await op.dispatch(s,t,4,-1,true,kind);
 assert.deepEqual(await fetchCodes(),arr);
}
console.log(JSON.stringify({vendor:a.info.vendor,words:arr.length,operators:4,exact:true,overflowRejected:true}));
op.close();d.destroy();
