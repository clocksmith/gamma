// Checks the byte layout, not provider speed or model quality.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {ranges,branches} from './pages.mjs';
const sha=x=>createHash('sha256').update(x).digest('hex');

let round=0;
for(let n=1;n<=32;n++)for(let a=0;a<2*n;a++)for(let b=a+1;b<=a+2*n;b++){
  const spec={capacityTokens:n,bytesPerToken:12,layout:'ring'};
  const got=ranges(spec,a,b).flatMap(([l,r])=>Array.from({length:(r-l)/12},(_,i)=>i+l/12));
  const want=[...new Set(Array.from({length:b-a},(_,i)=>(i+a)%n))].sort((x,y)=>x-y);
  assert.deepEqual(got,want);
  if(b<=n)assert.deepEqual(ranges({...spec,layout:'contiguous'},a,b),[[12*a,12*b]]);
  round++;
}
for(const [d,a,b] of [['ring',-1,1],['ring',0,0],['contiguous',1,7],['other',1,3]]){
  assert.throws(()=>ranges({capacityTokens:6,bytesPerToken:4,layout:d},a,b));
}
globalThis.GPUMapMode={READ:1};
globalThis.GPUBufferUsage={MAP_READ:1,COPY_DST:8};
let buffers=0,fail=false,uploads=0;
const device={
  createBuffer({size}){
    const array=new ArrayBuffer(size);
    let mapped=false;
    buffers++;
    return {
      dst:Buffer.from(array),
      mapAsync:async()=>{if(fail)throw Error('driver');mapped=true;},
      getMappedRange:()=>{assert(mapped);return array;},
      unmap(){assert(mapped);mapped=false;},
      destroy(){assert(!mapped);buffers--;}
    };
  },
  createCommandEncoder(){
    const f=[];
    return {copyBufferToBuffer(x,a,y,b,len){f.push(()=>assert.equal(x.copy(y.dst,b,a,a+len),len));},
      finish(){return ()=>f.forEach(fn=>fn());}};
  },
  queue:{
    submit(cmds){cmds.forEach(cmd=>cmd());},
    onSubmittedWorkDone:async()=>{},
    writeBuffer(dst,dpos,src,spos,len){uploads++;assert.equal(src.copy(dst,dpos,spos,spos+len),len);}
  }
};

const layerSpecs=Array.from({length:48},(_,i)=>({layout:i%6===5?'contiguous':'ring',
  capacityTokens:i%6===5?120:8+(i%4)*2,bytesPerToken:i%2?4:8}));
const storage=layerSpecs.flatMap(({capacityTokens:n,bytesPerToken:b})=>[Buffer.alloc(b*n),Buffer.alloc(b*n)]);
storage.push(...[12,16,12,24].map(n=>Buffer.alloc(n)));
const model={numLayers:48,layerSpecs,currentSeqLen:0,totalTokensSeen:0,_journalWindow:null,
  truncate(n){this.currentSeqLen=n;}};
const state={isGenerating:false,currentSeqLen:0,kvCache:model,loopSession:{slotSeqLens:new Int32Array(48)}};
function layout(s,n){
  assert.equal(model.currentSeqLen,n);
  assert.equal(model.totalTokensSeen,n);
  assert.equal(state.currentSeqLen,n);
  assert(state.loopSession.slotSeqLens.every(x=>x===n));
  const spans=storage.map((buf,i)=>{
    const c=layerSpecs[i>>1];
    return {buf,size:c?Math.min(n,c.capacityTokens)*c.bytesPerToken:buf.length};
  });
  const size=spans.reduce((acc,x)=>acc+x.size,0);
  return {spans,size,history:size-64};
}
function live(n){model.truncate(n);model.totalTokensSeen=state.currentSeqLen=n;state.loopSession.slotSeqLens.fill(n);}
function clear(){live(0);for(const b of storage)b.fill(0xf7);}
function roll(xs){
  for(const id of xs){
    const n=model.currentSeqLen;
    for(const [i,buf] of storage.entries()){
      const spec=layerSpecs[i>>1];
      const len=spec?spec.bytesPerToken:buf.length;
      const p=spec?(n%spec.capacityTokens)*len:0;
      for(let j=0;j<len;j++)buf[p+j]=(17*(i+1)+j+id+n*11)&255;
    }
    live(n+1);
  }
}
const history=()=>sha(Buffer.concat(layout(state,state.currentSeqLen).spans.map(x=>x.buf.subarray(0,x.size))));
const shelf=branches(device,state,layout);
const sign=xs=>sha(JSON.stringify(xs));
async function restore(t){
  clear();await t.snap.restore(t.ids,t.key);assert.equal(history(),t.snapshot);
}
async function next(t,...xs){
  if(t)await restore(t);
  roll(xs);
  const ids=(t?.ids||[]).concat(xs),key=sign(ids),snapshot=history();
  const snap=await shelf.capture(ids,key,!t);
  assert.equal(snap.signature,snapshot);
  assert.equal(buffers,0);
  return {ids,key,snapshot,snap};
}
const root=await next(null,1,2,3,4,5);
const a=await next(root,6,7,8,9,10,11,12);
const b=await next(root,15,16,17,18,19,20,21);
const c=await next(a,88,93,97,94,96,95);
const d=await next(c,...Array.from({length:39},(_,i)=>100+i));
const e=await next(b,55,45);
assert.equal(shelf.stats().retained.slots,6);
assert(shelf.resident().image<[root,a,b,c,d,e].reduce((s,t)=>s+t.snap.size,0));
for(const t of [a,c,root,e,d,b,root])await restore(t);
a.snap.destroy();b.snap.destroy();
for(const t of [d,e,c,root])await restore(t);
// A cancelled turn can erase the live buffers, never a historical copy.
roll([32,34,38]);await restore(e);
const u=uploads;
clear();
for(const [ids,k] of [[e.ids,root.key],[e.ids.slice(1),e.key],[[20,...e.ids.slice(1)],e.key]]){
  await assert.rejects(e.snap.restore(ids,k));
}
await assert.rejects(a.snap.restore(a.ids,a.key));
model._journalWindow={};
await assert.rejects(e.snap.restore(e.ids,e.key));
model._journalWindow=null;
assert.equal(u,uploads);
await restore(e);
await assert.rejects(shelf.capture(root.ids,root.key));
await assert.rejects(shelf.capture(e.ids,e.key,true));
await assert.rejects(e.snap.restore(e.ids,e.key));
roll([48]);
fail=true;
await assert.rejects(shelf.capture([...e.ids,48],e.key),/driver/);fail=false;
assert.equal(buffers,0);assert.equal(shelf.resident().slots,4);
clear();
const pending=e.snap.restore(e.ids,e.key);
await assert.rejects(shelf.capture(e.ids,e.key));
await pending;assert.equal(history(),e.snapshot);
root.snap.destroy();c.snap.destroy();
await restore(d);await restore(e);
d.snap.destroy();e.snap.destroy();assert.throws(()=>d.snap.destroy());
assert.equal(shelf.resident().bufferBytes,0);
console.log({rangeCases:round,restores:shelf.stats().once,uploads,buffers,final:shelf.resident()});
