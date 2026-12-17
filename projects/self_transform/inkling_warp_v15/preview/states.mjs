// Sample one token of an otherwise unchanged pass. The reader has no write access to model storage.
import assert from 'node:assert/strict';

export const STEPS=[6,18,30,42,48,49], SIZE=2304, BYTES=STEPS.length*SIZE*4;

export function watch(device) {
  let end=0, seen=0;
  const slot=device.createBuffer({size:BYTES, usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
  return {
    arm(n){
      assert.equal(end,0);
      assert(n>0);
      end=n;
      seen=0;
    },
    capture(rec,i,buf,p,n,d){
      if(p+n!==end||!STEPS.includes(i))return;
      assert.equal(i,STEPS[seen]);
      assert.equal(d,SIZE);
      const encoder=rec?.getEncoder()??device.createCommandEncoder();
      encoder.copyBufferToBuffer(buf,(n-1)*4*d,slot,seen*4*d,4*d);
      if(!rec)device.queue.submit([encoder.finish()]);
      seen++;
    },
    async finish(){
      assert(end&&seen===STEPS.length);
      await slot.mapAsync(GPUMapMode.READ);
      try {
        const data=Buffer.from(new Uint8Array(slot.getMappedRange()));
        assert.equal(data.byteLength,BYTES);
        assert(new Float32Array(data.buffer,data.byteOffset,data.length/4).every(Number.isFinite));
        return data;
      } finally {
        slot.unmap();end=0;
      }
    },
    destroy(){slot.destroy();}
  };
}
