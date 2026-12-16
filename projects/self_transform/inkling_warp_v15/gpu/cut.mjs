// Shorten a successful fixed-loop transaction before leaving its rollback scope.
// Requires append-only input, chronological convolution histories and a row journal.
import assert from 'node:assert/strict';

const families=['kConv','vConv','postAttnConv','postMlpConv'];

export function inspect(state,journal,shadow,k) {
  const {kvCache:cache,loopSession:s}=state;
  const {startPos:p,numTokens:n}=journal;
  assert(Number.isSafeInteger(k)&&Number.isSafeInteger(n)&&Number.isSafeInteger(p));
  assert(p>=0&&k>0&&k<n&&n<=s.historyLen);
  assert.equal(s.stateSlotCount,cache.numLayers);
  assert.equal(journal.currentSeqLen,p);
  assert.equal(journal.totalTokensSeen,p);
  assert.equal(state.currentSeqLen,p+n);
  assert.equal(cache.currentSeqLen,p+n);
  assert.equal(cache.totalTokensSeen,p+n);
  assert.equal(cache._journalWindow.start,p);
  assert.equal(cache._journalWindow.end,p+n);
  let scratch=0;
  for(const name of families){
    const bytes=4*s.widths[name];
    assert.equal(s.buffers[name].size,s.stateSlotCount*bytes*s.historyLen);
    assert.equal(s.shadowBuffers[name].size,s.buffers[name].size);
    scratch=Math.max(scratch,bytes*k);
  }
  const ranges=[];
  let i=0;
  for(let j=0;j<cache.numLayers;j++){
    const spec=cache.layerSpecs[j],capacity=spec.capacityTokens;
    assert(capacity>=n&&spec.bytesPerToken>0&&spec.bytesPerToken%4===0);
    assert.equal(s.slotSeqLens[j],p+n);
    assert.equal(shadow.slotSeqLens[j],p);
    assert.equal(journal.slotSeqLens[j],Math.min(capacity,p));
    assert.equal(cache.layers[j].seqLen,Math.min(capacity,p+n));
    if(spec.layout!=='ring'){
      assert(p+n<=capacity);
      continue; // Appended tail rows are outside the visible length after truncation.
    }
    let seen=0;
    while(seen<n){
      const r=journal.ranges[i++];
      const unit=spec.bytesPerToken;
      assert.equal(r.slotId,j);
      assert.equal(r.byteOffset,unit*((p+seen)%capacity));
      const count=r.bytes/unit;
      assert(Number.isInteger(count)&&count>0&&count+seen<=n);
      assert(r.byteOffset+r.bytes<=capacity*unit);
      assert(r.journalOffset>=0&&r.journalOffset+2*r.bytes<=journal.bytes);
      const skip=unit*Math.min(count,Math.max(0,k-seen));
      if(skip<r.bytes)ranges.push({r,skip});
      seen+=count;
    }
  }
  assert.equal(i,journal.ranges.length);
  if(journal.bytes)assert(cache._journalBuffer.size>=journal.bytes);
  return {scratch,ranges};
}

export function record(state,journal,shadow,k,encoder,tmp) {
  const {kvCache:cache,loopSession:s}=state;
  const {numTokens:n}=journal;
  const {ranges,scratch}=inspect(state,journal,shadow,k);
  assert(tmp.size>=scratch);
  let copies=0,moved=0;
  function copy(a,b,c,d,e){
    assert.notEqual(a,c);
    assert(b>=0&&d>=0&&e>0&&b+e<=a.size&&d+e<=c.size);
    encoder.copyBufferToBuffer(a,b,c,d,e);
    copies++;
    moved+=e;
  }
  for(const {r,skip} of ranges){
    const {keysGPU,valuesGPU}=cache.layers[r.slotId];
    for(const [i,buf] of [keysGPU,valuesGPU].entries()){
      copy(cache._journalBuffer,r.journalOffset+i*r.bytes+skip,buf,r.byteOffset+skip,r.bytes-skip);
    }
  }
  const h=s.historyLen;
  for(const name of families){
    const x=s.buffers[name],old=s.shadowBuffers[name],b=4*s.widths[name];
    for(let j=0;j<s.stateSlotCount;j++){
      const base=j*b*h;
      // Oldest to latest. The last n live rows are the entire tentative input.
      copy(x,base+(h-n)*b,tmp,0,k*b);
      copy(old,base+k*b,x,base,(h-k)*b);
      copy(tmp,0,x,base+(h-k)*b,k*b);
    }
  }
  return {copies,moved,scratch};
}

export function finish(state,journal,k) {
  const length=journal.startPos+k;
  state.kvCache.truncate(length);
  state.loopSession.slotSeqLens.fill(length);
  state.currentSeqLen=length;
}

export async function cut(device,state,journal,shadow,k,tmp) {
  const encoder=device.createCommandEncoder({label:'st15_cut'});
  const result=record(state,journal,shadow,k,encoder,tmp);
  device.queue.submit([encoder.finish()]);
  await device.queue.onSubmittedWorkDone();
  finish(state,journal,k);
  return result;
}
