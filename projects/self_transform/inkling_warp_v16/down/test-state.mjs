// Test a split last window, two scrambled address groups, readback order and stale row rejection.
import {watch,STEPS,BYTES} from './states.mjs';
import assert from 'node:assert/strict';

globalThis.GPUBufferUsage={COPY_DST:1,MAP_READ:2};globalThis.GPUMapMode={READ:1};
let busy=false,alive=0;
const device={
  createBuffer({size}){
    assert.equal(size,BYTES);
    const memory=new ArrayBuffer(size);
    alive++;
    return {memory,async mapAsync(){assert(!busy);busy=true;},
      getMappedRange(){assert(busy);return memory;},
      unmap(){busy=false;},destroy(){assert(!busy);alive--;}};
  },
  createCommandEncoder(){
    return {copyBufferToBuffer(src,p,dst,q,len){
      assert(!busy&&p+len<=src.byteLength);
      new Uint8Array(dst.memory,q,len).set(new Uint8Array(src,p,len));
    },finish(){}};
  },queue:{submit(){}}
};
const recorder={getEncoder:()=>device.createCommandEncoder()};
const array=(n,f)=>Float32Array.from({length:n},(_,i)=>f(i)).buffer;
function simulate(reader,p,n,rec,drop=false){
  for(const i of STEPS){
    reader.capture(rec,i,array(n*2304,r=>10000*i+Math.floor(r/2304)+p),p,n,2304);
  }
  reader.gates(rec,p,n,array(n*8,r=>p*8+r+1));
  const index=Array.from({length:n*8},(_,i)=>n*8-1-i);
  for(const parity of [0,1]){
    const ids=index.filter(k=>k%2===parity);
    if(drop&&parity)ids.shift();
    const group=ids.map((k,r)=>(k<<16)+(r%32<<8)+(k%128));
    reader.experts(rec,p,n,array(group.length*1152,r=>(p*8+ids[Math.floor(r/1152)])*1152+r%1152),group);
  }
}
for(const parts of [[7,2],[3,4,2],[5,1,1,1,1],[9],[4],[1,1,1,1]]){
  const w=watch(device);
  for(let round=0;round<3;round++){
    let offset=round*1000;
    const end=offset+parts.reduce((a,b)=>a+b,0);
    w.arm(end);
    for(const n of parts){
      simulate(w,offset,n,round%2?null:recorder);
      offset+=n;
    }
    const result=await w.finish();
    const y=new Float32Array(result.buffer,result.byteOffset,result.length/4);
    for(const [i,k] of STEPS.entries()){
      assert(y.subarray(i*2304,(i+1)*2304).every(x=>x===10000*k+end-1));
    }
    const b=STEPS.length*2304;
    assert(y.subarray(b,b+32).every((x,i)=>x===(end-4)*8+i+1));
    assert(y.subarray(b+32).every((x,i)=>x===Math.fround((end-4)*8*1152+i)));
  }
  w.destroy();
}
const bad=watch(device);
bad.arm(4);
simulate(bad,0,4,recorder,true);
await assert.rejects(bad.finish());
bad.destroy();
assert.equal(alive,0);
console.log('Verified 18 scrambled split or direct reads, rejected a missing expert row, bytes per observation',BYTES);
