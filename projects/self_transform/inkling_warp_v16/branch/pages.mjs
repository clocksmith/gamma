// Private, single-threaded append-only histories for one physical recurrent session.
// A snapshot owns slices of immutable blocks. Removing a parent cannot invalidate its descendants.
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';

const hash=()=>createHash('sha256');
const tick=()=>performance.now();
const integral=(n)=>Number.isSafeInteger(n)&&n>=0;
const digest=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);

// Convert the writes for [begin, end) to non-wrapping physical row ranges.
export function ranges(spec,begin,end){
  assert(integral(begin)&&integral(end)&&begin<end);
  const {layout,capacityTokens:n,bytesPerToken:b}=spec;
  assert(integral(n)&&n>0&&integral(b)&&b>0&&b%4===0);
  if(layout==='contiguous'){
    assert(end<=n);
    return [[begin*b,end*b]];
  }
  assert.equal(layout,'ring');
  if(end-begin>=n)return [[0,n*b]];
  const s=begin%n, k=end-begin;
  if(s+k<=n)return [[s*b,(s+k)*b]];
  return [[0,(s+k-n)*b],[s*b,n*b]];
}

function piece(block,pos,start,stop){
  assert(start>=0&&start<stop&&pos>=0&&pos+(stop-start)<=block.length);
  return {block,pos,start,stop};
}
function part(seg,a,b){
  assert(a>=seg.start&&b<=seg.stop);
  return piece(seg.block,seg.pos+(a-seg.start),a,b);
}
// Replace one continuous byte interval, splitting an inherited fragment at either end.
function cover(view,item){
  const before=[],after=[];
  for(const s of view){
    if(s.stop<=item.start)before.push(s);
    else if(s.start>=item.stop)after.push(s);
    else{
      if(s.start<item.start)before.push(part(s,s.start,item.start));
      if(s.stop>item.stop)after.push(part(s,item.stop,s.stop));
    }
  }
  return before.concat(item,after);
}

export function branches(device,state,layout){
  const queue=device.queue;
  const model=state.kvCache,loop=state.loopSession;
  const live=new Set();
  let scratch=null,active=null,busy=false;
  let read=0,write=0,once=0,copied=0,allocations=0;
  let stagingPeak=0,saveMs=0,verifyMs=0,restoreMs=0;
  let peaks={image:0,ids:0,fragments:0,slots:0,scratch:0,bufferBytes:0};
  const checkState=()=>{
    assert(!state.isGenerating && state.kvCache===model && state.loopSession===loop && !model._journalWindow);
  };
  function resident(){
    const blocks=new Set(),parts=new Set();
    let ids=0;
    for(const s of live){
      ids+=s.tokens.byteLength;
      for(const v of s.views)for(const seg of v){
        blocks.add(seg.block);
        parts.add(seg);
      }
    }
    let image=0;for(const block of blocks)image+=block.byteLength;
    const buffers=scratch?.length??0;
    const r={image,ids,fragments:parts.size,slots:live.size,scratch:buffers,bufferBytes:image+ids+buffers};
    for(const k of Object.keys(peaks))peaks[k]=Math.max(peaks[k],r[k]);
    return r;
  }
  function stats(){
    const retained=resident();
    return {retained,peaks:{...peaks},stagingPeak,read,write,copied,allocations,once,saveMs,restoreMs,verifyMs};
  }
  function check(s,ids,key){
    assert(live.has(s)&&s.key===key&&ids.length===s.n);
    for(let i=0;i<s.n;i++)assert.equal(s.tokens[i],ids[i]);
    checkState();
  }
  function validate(s){
    const sha=hash();
    let total=0;
    for(const [i,view] of s.views.entries()){
      let p=0;
      for(const el of view){
        assert.equal(el.start,p);
        assert(el.pos>=0&&el.stop>p&&el.pos+el.stop-p<=el.block.length);
        sha.update(el.block.subarray(el.pos,el.pos+el.stop-p));
        p=el.stop;
      }
      assert.equal(p,s.spans[i].size);
      total+=p;
    }
    assert.equal(total,s.size);
    return sha.digest('hex');
  }
  async function restore(s,ids,key){
    assert(!busy);busy=true;
    const t=tick();
    try{
      check(s,ids,key);
      assert(state.currentSeqLen===0 && model.currentSeqLen===0);
      active=null;
      // All ranges, hashes and buffer identities were checked at capture. No user data enters the views.
      for(const [i,x] of s.spans.entries()){
        const v=s.views[i];
        if(v.length===1)queue.writeBuffer(x.buf,0,v[0].block,v[0].pos,x.size);
        else {
          assert(scratch.length>=x.size);
          for(const el of v)el.block.copy(scratch,el.start,el.pos,el.pos+el.stop-el.start);
          copied+=x.size;
          queue.writeBuffer(x.buf,0,scratch,0,x.size);
        }
        write+=x.size;
        if((i+1)%8===0)await queue.onSubmittedWorkDone();
      }
      await queue.onSubmittedWorkDone();
      model.truncate(s.n);model.totalTokensSeen=s.n;state.currentSeqLen=s.n;
      loop.slotSeqLens.fill(s.n);
      const checkAgain=layout(state,s.n);
      assert.equal(checkAgain.spans.length,s.spans.length);
      for(const [i,x] of checkAgain.spans.entries()){
        assert(x.buf===s.spans[i].buf&&x.size===s.spans[i].size);
      }
      active=s;
      once++;
    }finally{busy=false;restoreMs+=tick()-t;}
  }
  async function capture(prefix,key,root=false){
    assert(!busy);busy=true;
    const t=tick();
    try{
      checkState();assert(digest(key));
      const from=root?null:active;
      if(root)assert(!live.size);
      else {
        assert(from&&live.has(from)&&from.n<prefix.length);
        for(let i=0;i<from.n;i++)assert.equal(prefix[i],from.tokens[i]);
      }
      const n=prefix.length,tokens=Int32Array.from(prefix);
      assert(n>0&&tokens.every((x,i)=>x===prefix[i]&&x>=0));
      const {spans,history,size}=layout(state,n);
      assert.equal(spans.length,2*model.numLayers+4);
      const views=spans.map((x,i)=>from?from.views[i]:[]);
      const records=[];
      const need=[0,0];
      let max=0;
      for(const [i,x] of spans.entries()){
        if(from)assert(x.buf===from.spans[i].buf);
        const aux=Number(i>=2*model.numLayers);
        const changed=aux?[[0,x.size]]:ranges(model.layerSpecs[i>>1],from?.n??0,n);
        max=Math.max(max,x.size);
        for(const [a,b] of changed){
          assert(b<=x.size && a<b && a%4===0 && b%4===0);
          records.push({i,a,b,aux,pos:need[aux]});
          need[aux]+=b-a;
        }
      }
      // Keep overwritten recurrent histories in separate allocations so old ones are collectible.
      const blocks=need.map(num=>Buffer.allocUnsafeSlow(num));
      allocations+=2;
      for(let i=0;i<records.length;i+=8){
        const segment=records.slice(i,i+8);
        const bytes=segment.reduce((n,s)=>n+s.b-s.a,0);
        assert(bytes>0);
        stagingPeak=Math.max(bytes,stagingPeak);
        const buffer=device.createBuffer({size:bytes,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST});
        let mapped=false;
        try{
          const cmd=device.createCommandEncoder();
          let offset=0;
          for(const r of segment){
            cmd.copyBufferToBuffer(spans[r.i].buf,r.a,buffer,offset,r.b-r.a);
            offset+=r.b-r.a;
          }
          queue.submit([cmd.finish()]);
          await buffer.mapAsync(GPUMapMode.READ);mapped=true;
          const data=Buffer.from(buffer.getMappedRange());
          offset=0;
          for(const r of segment){
            const block=blocks[r.aux],length=r.b-r.a;
            assert.equal(data.copy(block,r.pos,offset,offset+length),length);
            views[r.i]=cover(views[r.i],piece(block,r.pos,r.a,r.b));
            offset+=length;
          }
          read+=bytes;
        }finally{if(mapped)buffer.unmap();buffer.destroy();}
      }
      if(!scratch||scratch.length<max)scratch=Buffer.allocUnsafeSlow(max);
      const s={n,size,spans,history,tokens,views,key};
      const start=tick();
      const signature=validate(s);
      verifyMs+=tick()-start;
      live.add(s);
      resident();
      function remove(){
        assert(!busy&&live.delete(s));
        if(active===s)active=null;
        s.views=null;s.spans=null;s.tokens=null;
        if(!live.size)scratch=null;
      }
      return Object.freeze({size,history,n,signature,meta:tokens.byteLength+64,stored:need[0]+need[1],
        restore:(ids,k)=>restore(s,ids,k),destroy:remove,check:(ids,k)=>check(s,ids,k)});
    }finally{busy=false;saveMs+=tick()-t;}
  }
  return Object.freeze({capture,stats,resident});
}
