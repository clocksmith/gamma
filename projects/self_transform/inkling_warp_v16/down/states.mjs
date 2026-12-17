// Observe all 32 addressed activations BEFORE a later group reuses the same staging rows.
// Read only the final four positions reaching the last convolution for a binary decision.
import assert from 'node:assert/strict';

const D=2304, H=1152, K=8, W=4;
export const STEPS=[0,6,36,42,48,49];
const WEIGHTS=D*STEPS.length, ACT=WEIGHTS+W*K;
export const BYTES=4*(ACT+W*K*H);

export function watch(device) {
  const slot=device.createBuffer({size:BYTES,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
  let end=0, seen=0, positions, routes;
  function put(rec,buf,source,target,length){
    const e=rec?.getEncoder()??device.createCommandEncoder();
    e.copyBufferToBuffer(buf,4*source,slot,4*target,4*length);
    if(!rec)device.queue.submit([e.finish()]);
  }
  return {
    arm(n){
      assert(n>=W&&!end);
      end=n;seen=0;positions=new Set();routes=new Set();
    },
    capture(rec,i,buf,p,n,d){
      if(!end||p+n!==end||!STEPS.includes(i))return;
      assert.equal(STEPS[seen],i);
      assert.equal(d,D);
      put(rec,buf,(n-1)*D,seen*D,D);
      seen++;
    },
    gates(rec,p,n,buf){
      if(!end)return;
      assert(p+n<=end);
      for(let word=Math.max(0,end-W-p);word<n;word++){
        const r=p+word-end+W;
        assert(r>=0&&r<W&&!positions.has(r));
        put(rec,buf,K*word,WEIGHTS+K*r,K);
        positions.add(r);
      }
    },
    experts(rec,p,n,buf,group){
      if(!end||p+n<=end-W)return;
      assert(p+n<=end);
      for(const [a,descriptor] of group.entries()){
        const index=descriptor>>>16;
        assert(index<K*n);
        const destination=(p-end+W)*K+index;
        if(destination<0)continue;
        assert(destination<W*K&&!routes.has(destination));
        put(rec,buf,a*H,ACT+H*destination,H);
        routes.add(destination);
      }
    },
    async finish(){
      assert(end&&seen===STEPS.length&&positions.size===W&&routes.size===W*K);
      await slot.mapAsync(GPUMapMode.READ);
      try{
        const data=Buffer.from(new Uint8Array(slot.getMappedRange()));
        const floats=new Float32Array(data.buffer,data.byteOffset,data.byteLength/4);
        assert.equal(data.byteLength,BYTES);assert(floats.every(Number.isFinite));
        assert(floats.subarray(WEIGHTS,ACT).every(v=>v>=0));
        for(let k=0;k<W;k++)assert(floats.subarray(WEIGHTS+k*K,WEIGHTS+(k+1)*K).some(v=>v>0));
        return data;
      }finally{slot.unmap();end=0;}
    },
    destroy(){slot.destroy();}
  };
}
