// The source tensor owns the index. There is one physical row for each expert.
// All transforms below concern addressing, never the packed parameter bytes.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';

const fields=['gate_up_proj','gate_up_proj_scale','down_proj','down_proj_scale'];
const widths=[[2654208,331776,1327104,165888],[5308416,165888,2654208,82944]];
const block=16*1024*1024;
const total=15670444032;
const original='28a1a13c77b11535812f1cc952ece5912b21858bc8d218121d6a86bd3b9a2673';

export function chunks(model) {
  const list=model.shards.map(()=>[]);
  const sizes=[];
  let logical=0;
  for(let i=0;i<24;i++){
    sizes.push([]);
    for(const [j,field] of fields.entries()){
      const loc=model.tensors['model.layers.'+i+'.mlp.experts.'+field];
      const size=128*widths[+(i>=20)][j];
      assert.equal(loc.shape[0],128);
      assert.equal(loc.size,size);
      sizes[i].push(size);
      let offset=0;
      for(const s of loc.spans??[loc]){
        const k=s.shardIndex??s.shard;
        assert(Number.isInteger(k)&&list[k]&&s.offset>=0&&s.size>0);
        assert(s.offset+s.size<=model.shards[k].size);
        assert(!(s.offset%4||s.size%4));
        for(let n=0;n<s.size;n+=block){
          const length=Math.min(block,s.size-n);
          list[k].push({i,j,offset:offset+n,start:s.offset+n,length});
        }
        offset+=s.size;
      }
      assert.equal(offset,size);
      logical+=size;
    }
  }
  assert.equal(logical,total);
  return {sizes,list};
}

export async function openBanks(device,root,model,hash,guard,packet,expected,stream){
  assert.equal(stream,false);
  assert.equal(model.hashAlgorithm,'blake3');
  assert.equal(model.shards.length,282);
  // Keep the same history identity and validate the legacy placement input.
  // The actual address of a row here is its logical expert number.
  assert.equal(createHash('sha256').update(packet).digest('hex'),expected);
  const {sizes,list}=chunks(model);
  const U=GPUBufferUsage,{queue}=device;
  const max=Math.max(...sizes.flat());
  assert(device.limits.maxStorageBufferBindingSize>=max && device.limits.maxBufferSize>=max);
  const tiers=sizes.map((row,i)=>({gpu:row.map((size,j)=>{
    const b=device.createBuffer({size,label:i+'/'+fields[j],usage:U.STORAGE|U.COPY_DST|U.COPY_SRC});
    assert.equal(b.size,size);
    return b;
  })}));
  let gpuCount=0,last=0;
  const source=createHash('sha256');
  for(const [k,shard] of model.shards.entries()){
    guard();
    assert.equal(shard.index,k);
    const b=readFileSync(resolve(root,shard.filename));
    assert.equal(b.length,shard.size);
    assert.equal(hash(b).toString('hex'),shard.hash,'shard '+k);
    for(const {i,j,offset,start,length} of list[k]){
      source.update(b.subarray(start,start+length));
      queue.writeBuffer(tiers[i].gpu[j],offset,b.buffer,b.byteOffset+start,length);
      gpuCount+=length;
      if(gpuCount-last>=48*1024*1024){
        queue.submit([]);await queue.onSubmittedWorkDone();last=gpuCount;guard();
      }
    }
  }
  queue.submit([]);await queue.onSubmittedWorkDone();
  assert.equal(gpuCount,total);assert.equal(source.digest('hex'),original);

  async function audit(){
    const t=performance.now(),h=createHash('sha256'),limit=2*block;
    const check=device.createBuffer({size:limit,label:'bank audit',usage:U.MAP_READ|U.COPY_DST});
    let bytes=0,count=0,enc;
    async function flush(){
      if(!count)return;
      guard();
      queue.submit([enc.finish()]);
      await check.mapAsync(GPUMapMode.READ,0,count);
      h.update(new Uint8Array(check.getMappedRange(0,count)));
      check.unmap();bytes+=count;count=0;enc=undefined;
    }
    try{
      for(const {i,j,offset,length} of list.flat()){
        if(count+length>limit)await flush();
        enc??=device.createCommandEncoder();
        enc.copyBufferToBuffer(tiers[i].gpu[j],offset,check,count,length);
        count+=length;
      }
      await flush();
      assert.equal(h.digest('hex'),original);
      assert.equal(bytes,total);
      return {digest:original,bytes,scratch:limit,ms:performance.now()-t};
    }finally{check.destroy();}
  }
  return {tiers,original,audit,bytes:total,hostCount:0,gpuCount,
    destroy(){for(const b of tiers)b.gpu.forEach(q=>q.destroy());}};
}
