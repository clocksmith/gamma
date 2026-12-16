// Verify byte moves against direct append of the committed inputs.
// Import the original row journal after replacing its device binding with local byte arrays.
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {record,finish} from './cut.mjs';

const journal=readFileSync(resolve(process.argv[2],'src/inference/kv-cache/mixed-row-journal.js'),'utf8');
const digest=createHash('sha256').update(journal).digest('hex');
assert.equal(digest,'1d195533cd40b144318685c1beafbfeddc95f2d6abb4b0d0857825c1e4164091');
const sim=journal.replace("import { getDevice } from '../../gpu/device.js';",
  'const GPUBufferUsage={COPY_DST:1,COPY_SRC:2},getDevice=()=>({createBuffer({size}){return {data:Buffer.alloc(size),size};}});');
const {captureRowJournal,recordRowJournalRestore,restoreRowJournalMetadata}=
  await import('data:text/javascript;base64,'+Buffer.from(sim).toString('base64'));
let seed=151937;
function memory(size){
  const data=Buffer.alloc(size);
  for(let j=0;j<size;j+=4)data.writeUInt32LE(seed=(Math.imul(seed,1664525)+1013904223)>>>0,j);
  return {data,size};
}
const encoder={copyBufferToBuffer(src,i,dst,j,n){
  assert.notEqual(src,dst);assert.equal((i|j|n)%4,0);
  assert.equal(src.data.copy(dst.data,j,i,i+n),n);
}};
const types=['keysGPU','valuesGPU'];
let wraps=0,cases=0,copies=0,bytes=0;
const trace=createHash('sha256');
for(let h=2;h<=5;h++)for(let n=2;n<=h;n++)for(let k=1;k<n;k++)for(let p=0;p<35;p++){
  const slots=6, count=()=>new Int32Array(slots).fill(p);
  const s={stateSlotCount:slots,slotSeqLens:count(),historyLen:h,
    widths:{kConv:2,vConv:3,postAttnConv:7,postMlpConv:9},buffers:{},shadowBuffers:{}};
  const specs=Array.from({length:slots},(_,j)=>({layout:j%3===0?'full':'ring',
    capacityTokens:j%3===0?41:h+j-1,bytesPerToken:4*(j+1)}));
  const layers=specs.map(({capacityTokens:c,bytesPerToken:b})=>
    ({seqLen:Math.min(p,c),keysGPU:memory(c*b),valuesGPU:memory(c*b)}));
  const cache={_journalWindow:null,layerSpecs:specs,numLayers:slots,layers,currentSeqLen:p,totalTokensSeen:p,
    truncate(l){this.totalTokensSeen=this.currentSeqLen=l;
      layers.forEach((layer,j)=>layer.seqLen=Math.min(l,specs[j].capacityTokens));}};
  const initial=layers.map(r=>types.map(type=>Buffer.from(r[type].data)));
  const plan=captureRowJournal(cache,encoder,p,n);
  const expected=layers.map((r,j)=>types.map(type=>{
    const {capacityTokens:c,bytesPerToken:b}=specs[j], wanted=Buffer.from(r[type].data);
    if(p%c+n>c)wraps++;
    for(let l=0;l<n;l++){
      const next=memory(b).data;
      next.copy(r[type].data,(p+l)%c*b);
      if(l<k)next.copy(wanted,(p+l)%c*b);
    }
    return wanted;
  }));
  cache.truncate(p+n);
  const conv={};
  for(const [name,width] of Object.entries(s.widths)){
    const b=width*4;
    const old=s.shadowBuffers[name]=memory(slots*h*b);
    const cur=s.buffers[name]=memory(slots*h*b);
    conv[name]=Buffer.alloc(old.size);
    for(let j=0;j<slots;j++){
      const lo=j*h*b;
      const full=Buffer.concat([old.data.subarray(lo,lo+h*b),memory(n*b).data]);
      full.copy(cur.data,lo,n*b);
      full.copy(conv[name],lo,k*b,(k+h)*b);
    }
  }
  const shadow={slotSeqLens:count()};
  s.slotSeqLens.fill(p+n);
  const state={loopSession:s,kvCache:cache,currentSeqLen:p+n};
  const tmp=memory(4*k*9);
  const reject=(u,m)=>assert.throws(()=>record(state,plan,shadow,u,{copyBufferToBuffer(){throw Error('write');}},m),
      e=>e.name==='AssertionError');
  reject(0,tmp);reject(n,tmp);reject(k,{size:tmp.size-4});
  const q=record(state,plan,shadow,k,encoder,tmp);
  finish(state,plan,k);
  assert.equal(state.currentSeqLen,p+k);
  assert.equal(cache.currentSeqLen,p+k);
  assert.equal(cache.totalTokensSeen,p+k);
  for(const [name,block] of Object.entries(conv)){
    assert.deepEqual(s.buffers[name].data,block);
    trace.update(block);
  }
  for(let j=0;j<slots;j++){
    const {capacityTokens:c,bytesPerToken:b,layout}=specs[j];
    assert.equal(s.slotSeqLens[j],p+k);
    assert.equal(layers[j].seqLen,Math.min(p+k,c));
    const length=(layout==='ring'?c:p+k)*b;
    for(const [t,name] of types.entries()){
      const x=layers[j][name].data.subarray(0,length);
      assert.deepEqual(x,expected[j][t].subarray(0,length));trace.update(x);
    }
  }
  // The original journal is still usable if cancellation arrives before publication.
  recordRowJournalRestore(cache,encoder,plan);
  restoreRowJournalMetadata(cache,plan);
  for(let j=0;j<slots;j++)for(const [t,name] of types.entries()){
    const q=specs[j],length=(q.layout==='ring'?q.capacityTokens:p)*q.bytesPerToken;
    assert.deepEqual(layers[j][name].data.subarray(0,length),initial[j][t].subarray(0,length));
  }
  copies+=q.copies;bytes+=q.moved;cases++;
}
console.log(JSON.stringify({digest,cases,wraps,copies,bytes,sha:trace.digest('hex')}));
