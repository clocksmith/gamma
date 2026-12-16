// A fork of one specific recurrent history. Never infer compatibility from a string prefix.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

const conv=['kConv','vConv','postAttnConv','postMlpConv'];
function layout(state,n){
  const c=state.kvCache, s=state.loopSession;
  assert.equal(c.numLayers,48);
  assert.equal(c.currentSeqLen,n);
  assert.equal(c.totalTokensSeen,n);
  assert.equal(state.currentSeqLen,n);
  assert.equal(c._journalWindow,null);
  assert.equal(s.historyLen,3);
  assert.equal(s.slotSeqLens.length,48);
  assert([...s.slotSeqLens].every(x=>x===n));
  const spans=[];
  let pos=0;
  function add(buf,size){
    assert(size>0&&size%4===0&&size<=buf.size);
    spans.push({buf,size,pos});pos+=size;
  }
  for(let i=0;i<48;i++){
    const l=c.layers[i], spec=c.layerSpecs[i];
    assert.equal(l.seqLen,Math.min(n,spec.capacityTokens));
    const size=l.seqLen*spec.bytesPerToken;
    add(l.keysGPU,size);add(l.valuesGPU,size);
  }
  const history=pos;
  for(const k of conv)add(s.buffers[k],s.buffers[k].size);
  return {spans,history,size:pos};
}

export function capture(device,state,prefix,identity){
  const n=prefix.length;
  assert(n>0&&!state.isGenerating&&typeof identity==='string'&&identity.length===64);
  const tokens=Int32Array.from(prefix);
  assert.deepEqual(prefix,[...tokens]);
  const {spans,history,size}=layout(state,n);
  let snap=device.createBuffer({size,usage:GPUBufferUsage.COPY_SRC|GPUBufferUsage.COPY_DST,label:'st15_warm'});
  const enc=device.createCommandEncoder();
  try{
    for(const {buf,pos,size} of spans)enc.copyBufferToBuffer(buf,0,snap,pos,size);
    device.queue.submit([enc.finish()]);
  }catch(e){snap.destroy();throw e;}
  function identify(ids,key) {
    assert(snap&&!state.isGenerating&&identity===key&&ids.length>n);
    for(let k=0;k<n;k++)assert.equal(tokens[k],ids[k]);
    return ids.slice(n);
  }
  return {n,history,size,meta:tokens.byteLength+32,identify,
    restore(ids,key){
      const suffix=identify(ids,key);
      const c=state.kvCache,s=state.loopSession;
      assert.equal(c._journalWindow,null);
      assert.equal(state.currentSeqLen,0);
      assert.equal(c.currentSeqLen,0);
      const commands=device.createCommandEncoder();
      for(const {buf,pos,size} of spans)commands.copyBufferToBuffer(snap,pos,buf,0,size);
      device.queue.submit([commands.finish()]);
      c.truncate(n);
      c.totalTokensSeen=n;
      state.currentSeqLen=n;
      s.slotSeqLens.fill(n);
      const check=layout(state,n);
      for(const [i,x] of check.spans.entries())assert(x.buf===spans[i].buf&&x.size===spans[i].size);
      return suffix;
    },
    destroy(){snap?.destroy();snap=null;}
  };
}

export async function historyDigest(device,state,n){
  const {spans}=layout(state,n);
  const h=createHash('sha256');
  for(let j=0;j<spans.length;j+=12){
    const chunk=spans.slice(j,j+12);
    const size=chunk.reduce((v,x)=>v+x.size,0);
    const b=device.createBuffer({size,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST});
    const enc=device.createCommandEncoder();
    try{
      for(const x of chunk)enc.copyBufferToBuffer(x.buf,0,b,x.pos-chunk[0].pos,x.size);
      device.queue.submit([enc.finish()]);
      await b.mapAsync(GPUMapMode.READ);
      h.update(Buffer.from(b.getMappedRange()));
      b.unmap();
    }finally{b.destroy();}
  }
  return h.digest('hex');
}
