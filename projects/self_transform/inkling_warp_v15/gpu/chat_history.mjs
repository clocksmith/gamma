// layout, assert and createHash come from the original Doppler history checker.
// Host snapshots use one active device cache, even for a long transcript.
export async function archive(device,state,prefix,key) {
  assert(!state.isGenerating && key.length===64);
  const n=prefix.length, tokens=Int32Array.from(prefix);
  assert.deepEqual(prefix,[...tokens]);
  const {spans,history,size}=layout(state,n);
  const image=Buffer.allocUnsafeSlow(size);
  const digest=createHash('sha256');
  const {queue}=device;
  for(let j=0;j<spans.length;j+=8){
    const group=spans.slice(j,j+8);
    const length=group.reduce((n,x)=>n+x.size,0);
    const b=device.createBuffer({size:length,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST});
    const cmd=device.createCommandEncoder();
    try{
      for(const x of group)cmd.copyBufferToBuffer(x.buf,0,b,x.pos-group[0].pos,x.size);
      queue.submit([cmd.finish()]);
      await b.mapAsync(GPUMapMode.READ);
      const value=Buffer.from(b.getMappedRange());
      value.copy(image,group[0].pos);
      digest.update(value);b.unmap();
    }finally{b.destroy();}
  }
  const signature=digest.digest('hex');
  let active=true;
  function check(ids,identity){
    assert(active&&!state.isGenerating&&ids.length>=n&&identity===key);
    for(let i=0;i<n;i++)assert.equal(tokens[i],ids[i]);
  }
  return {n,history,size,signature,meta:tokens.byteLength+64,check,
    async restore(ids,identity){
      check(ids,identity);
      const c=state.kvCache,loop=state.loopSession;
      assert(!c._journalWindow && state.currentSeqLen===0 && c.currentSeqLen===0);
      // Bound driver uploads, including while another connection is present.
      for(let i=0;i<spans.length;i++){
        const {buf,pos,size}=spans[i];
        queue.writeBuffer(buf,0,image,pos,size);
        if((i+1)%8===0)await queue.onSubmittedWorkDone();
      }
      await queue.onSubmittedWorkDone();
      c.truncate(n);
      c.totalTokensSeen=n;
      state.currentSeqLen=n;
      loop.slotSeqLens.fill(n);
      const again=layout(state,n);
      for(const [i,x] of again.spans.entries())assert(x.buf===spans[i].buf&&x.size===spans[i].size);
    },
    destroy(){active=false;}
  };
}
