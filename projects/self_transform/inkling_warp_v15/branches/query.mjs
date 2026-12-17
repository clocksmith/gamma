// Only a single scheduler turn may own this research process. Each temporary
// suffix consumes one uncommitted prefill chunk. It cannot be continued.
import assert from 'node:assert/strict';
import {sha} from './rivals.mjs';
import {acquireBuffer, releaseBuffer} from './src/memory/buffer-pool.js';
import {computeLogits} from './src/inference/pipelines/text/logits/index.js';
import {getLogitsConfig, getLogitsWeights} from './src/inference/pipelines/text/logits/logits-config.js';

export async function ask({device,state,gen,opts,ids,width,ends,tokens}) {
  const n=ids.length, pos=state.currentSeqLen;
  assert(pos>=3000 && pos+n<=8192 && n>=2 && n<=64);
  assert(width===0 || (width===16 && n%width===0));
  assert(ends.length>0 && ends.length<=4);
  assert(ends.every((p,j)=>Number.isSafeInteger(p)&&p>=0&&p<n&&(!j||p>ends[j-1])));
  assert(!globalThis.study.query);
  const job={n,width,attention:0,scale:0,convolution:0,slots:0};
  const holder=globalThis.study;
  holder.query=job;
  const t=performance.now(),slots=[];
  try{
    const h=await gen._prefillInputIdsToHidden(ids,{...opts});
    assert.equal(h.numTokens,n);
    assert.equal(h.startPos,pos);
    assert.equal(job.slots,48);assert.equal(job.attention,48);
    assert.equal(job.scale,96);assert.equal(job.convolution,192);
    const stride=h.config.hiddenSize*h.activationBytes;
    assert.equal(stride,2304*4);
    const recorder=h.currentRecorder;
    const enc=recorder?.getEncoder()??device.createCommandEncoder();
    for(const p of ends){
      const row=acquireBuffer(stride,undefined,'one_review_position');
      slots.push(row);
      enc.copyBufferToBuffer(h.currentHiddenBuffer,p*stride,row,0,stride);
    }
    if(!recorder)device.queue.submit([enc.finish()]);
    await gen._commitPrefillHiddenChunk(h);
    // Only the single JS cursor advances here. All slot and convolution writes
    // are suppressed in the private kernels. An independent digest checks this.
    assert.equal(state.currentSeqLen,pos+n);
    state.currentSeqLen=pos;
    holder.query=null;
    const hidden=performance.now(),fields=[];
    for(const row of slots){
      const logits=await computeLogits(row,1,getLogitsWeights(state),getLogitsConfig(state,'prefill'),
        state.useGPU,state.debugFlags,undefined,h.debugCheckBuffer,state.runtimeConfig.shared.debug.probes,
        {lastPositionOnly:true},state.operatorDiagnostics);
      assert(logits instanceof Float32Array && logits.length>200010);
      const scores=[logits[tokens['0']],logits[tokens['1']]];
      assert(scores.every(Number.isFinite));
      fields.push({scores,chosen:String(Number(scores[1]>scores[0])),
        hash:sha(Buffer.from(logits.buffer,logits.byteOffset,logits.byteLength))});
    }
    await device.queue.onSubmittedWorkDone();
    return {fields,job,hidden:hidden-t,head:performance.now()-hidden};
  }finally{
    // A failed projection aborts the worker. Never reuse a rejected state.
    holder.query=null;
    for(const b of slots)releaseBuffer(b);
  }
}
