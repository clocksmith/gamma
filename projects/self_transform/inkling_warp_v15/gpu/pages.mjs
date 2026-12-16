// One checkpoint. The recurrent banks stay on the device. Every outer expert
// keeps its original address within a common scratch allocation for each field.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';

export const hot = i => i >= 6 && i < 18;
const fields=['gate_up_proj','gate_up_proj_scale','down_proj','down_proj_scale'];
const cold = Array.from({length:24},(_,i)=>i).filter(i=>!hot(i));
const digest = bank=>{
  const h=createHash('sha256');
  for(const i of cold) for(const view of bank.get(i)) h.update(view);
  return h.digest('hex');
};

export function readHost(root,model,hash,guard) {
  assert.equal(model.hashAlgorithm,'blake3');
  assert.equal(model.shards.length,282);
  const bank=new Map(), pieces=model.shards.map(()=>[]);
  let bytes=0;
  for(const i of cold){
    const parts=[];
    for(const name of fields){
      const loc=model.tensors['model.layers.'+i+'.mlp.experts.'+name];
      assert(loc.shape[0]===128 && loc.size%128===0);
      const data=Buffer.allocUnsafe(loc.size);
      let dst=0;
      for(const s of loc.spans??[loc]){
        pieces[s.shardIndex??s.shard].push({data,dst,offset:s.offset,size:s.size});
        dst+=s.size;
      }
      assert.equal(dst,data.length);
      parts.push(data);
      bytes+=dst;
    }
    bank.set(i,parts);
  }
  assert.equal(bytes,8790736896);
  for(const [k,shard] of model.shards.entries()){
    guard();
    assert.equal(shard.index,k);
    const b=readFileSync(resolve(root,shard.filename));
    assert.equal(b.length,shard.size);
    assert.equal(hash(b).toString('hex'),shard.hash,'shard '+k);
    for(const p of pieces[k]){
      assert.equal(b.copy(p.data,p.dst,p.offset,p.offset+p.size),p.size);
    }
  }
  const sha=digest(bank);
  return {bank,sha,bytes,check(){assert.equal(digest(bank),sha);}};
}

// The two formats have different byte counts per expert. The smallest
// addressable interval is half the largest row in each field. Store one
// owner per interval. A hit requires every interval to have the same owner.
export function directory(bank) {
  const sizes=fields.map((_,j)=>Math.max(...cold.map(i=>bank.get(i)[j].length)));
  const owners=sizes.map(()=>new Int32Array(256).fill(-1));
  const units=sizes.map(n=>n/256);
  const invalidate=()=>owners.forEach(o=>o.fill(-1));
  const requests=function*(i,ids,allowHits) {
    assert(bank.has(i) && ids.length===new Set(ids).size);
    for(let j=0;j<4;j++){
      const data=bank.get(i)[j], width=data.length/128, n=width/units[j];
      assert(n===1||n===2);
      const o=owners[j];
      for(const e of ids){
        assert(Number.isInteger(e)&&e>=0&&e<128);
        const key=128*i+e, p=e*n;
        const hit=allowHits && o[p]===key && o[p+n-1]===key;
        yield {j,data,offset:width*e,width,hit};
        if(!hit) o.fill(key,p,p+n);
      }
    }
  };
  return {sizes,requests,invalidate};
}

export function attachBanks(device,host,guard){
  const d=directory(host.bank);
  const {queue}=device;
  const U=GPUBufferUsage;
  const gpu=d.sizes.map((size,k)=>device.createBuffer({label:'outer-'+fields[k],
    size,usage:U.STORAGE|U.COPY_DST|U.COPY_SRC}));
  const bytes=d.sizes.reduce((a,b)=>a+b);
  assert.equal(bytes,1082916864);
  const staging=device.createBuffer({size:1024*8*4,usage:U.MAP_READ|U.COPY_DST,label:'router choices'});
  let v,trace,allowHits;
  function reset(hits=true){
    d.invalidate();
    allowHits=hits;
    v={outer:0,rows:0,experts:0,coldBytes:0,upload:0,miss:0,hit:0,readback:0,pagingMs:0};
    trace=createHash('sha256');
  }
  async function page(recorder,w,indices,n,k){
    const start=performance.now();
    guard();
    const i=w.studyLayer;
    assert(Number.isInteger(i)&&!hot(i)&&k===8&&n>=1&&n<=1024);
    assert.equal(i,v.outer%12<6?v.outer%12:v.outer%12+12,'outer order');
    const size=n*k*4;
    if(recorder){
      recorder.getEncoder().copyBufferToBuffer(indices,0,staging,0,size);
      recorder.submitPartial();
    } else {
      const e=device.createCommandEncoder();
      e.copyBufferToBuffer(indices,0,staging,0,size);
      queue.submit([e.finish()]);
    }
    await staging.mapAsync(GPUMapMode.READ,0,size);
    const ids=new Uint32Array(staging.getMappedRange(0,size).slice(0));
    staging.unmap();
    for(let q=0;q<ids.length;q+=k) assert.equal(new Set(ids.subarray(q,q+k)).size,k);
    trace.update(new Uint8Array(ids.buffer));
    const unique=[...new Set(ids)];
    v.experts+=unique.length;
    v.readback+=size;
    v.outer++;
    v.rows+=n;
    let queued=0;
    for(const r of d.requests(i,unique,allowHits)){
      v.coldBytes+=r.width;
      if(r.hit){v.hit++; continue;}
      // Mapping above has completed all preceding commands which could
      // still read the shared location. Submit writes before its next use.
      queue.writeBuffer(gpu[r.j],r.offset,r.data.buffer,r.data.byteOffset+r.offset,r.width);
      v.upload+=r.width;
      v.miss++;
      queued+=r.width;
      if(queued>=64*1024*1024){
        queue.submit([]);
        await queue.onSubmittedWorkDone();
        guard();
        queued=0;
      }
    }
    if(queued) queue.submit([]);
    v.pagingMs+=performance.now()-start;
    return {...w,gateUpProj:{...w.gateUpProj,weights:gpu[0],scales:gpu[1]},
                 downProj:{...w.downProj,weights:gpu[2],scales:gpu[3]}};
  }
  return {page,bytes,reset,stats(){return {...v,orders:trace.digest('hex')};},
          destroy(){staging.destroy();gpu.forEach(b=>b.destroy());}};
}
