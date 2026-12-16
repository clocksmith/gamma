// One logical expert table split between the GPU and host. 64 per layer on each.
// Every ID passed to the compiled matrices carries its canonical expert, its
// physical address and its original route in the output, including ties.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';

const sha=b=>createHash('sha256').update(b).digest('hex');
const fields=['gate_up_proj','gate_up_proj_scale','down_proj','down_proj_scale'];
const widths=[[2654208,331776,1327104,165888],[5308416,165888,2654208,82944]];
const rows=i=>widths[+(i>=20)];
const cap=i=>i>=20?14:28;
const sum=v=>v.reduce((x,y)=>x+y,0);
const total=7835222016;
const emit=(a,fn)=>Array.from({length:a},(_,i)=>fn(i));

export function readTable(packet,expected){
  assert.equal(packet.length,424);
  assert.equal(sha(packet),expected);
  assert.equal(packet.subarray(0,8).toString(),'Rplace01');
  assert.equal(sha(packet.subarray(0,392)),packet.subarray(392).toString('hex'));
  return emit(24,i=>{
    let gpu=0,host=0;
    const pos=emit(128,k=>(packet[8+16*i+(k>>3)]&(1<<(k%8)))?gpu++:64+host++);
    assert.equal(gpu,64);assert.equal(host,64);
    assert.equal(new Set(pos).size,128);
    return pos;
  });
}

// Partition the original token-major route list, assigning every entry exactly once.
// Limit each host group so all four staged fields fit beside all device-resident rows.
export function divide(layer,ids,table){
  assert(ids.length>0 && ids.length<=8192 && ids.length%8===0);
  const addr=new Map(), groups=[{ids:[],hostRows:[]}], limit=cap(layer);
  for(let r=0;r<ids.length;r++){
    const e=ids[r], slot=table[e];
    assert(e<128 && slot>=0 && slot<128);
    let group=0, j=slot;
    if(slot>=64){
      if(!addr.has(slot)){
        addr.set(slot,addr.size);
        if((addr.size-1)%limit===0)groups.push({ids:[],hostRows:[]});
        groups.at(-1).hostRows.push(slot-64);
      }
      const t=addr.get(slot);
      group=1+Math.floor(t/limit);
      j=t%limit;
    }
    groups[group].ids.push((r<<16)|(j<<8)|e);
  }
  return groups.filter(x=>x.ids.length>0);
}

// Slice any span by physical row, including spans that start or end inside a row.
export function* fragments(start,n,width,table){
  for(let t=0,at=start;t<n;){
    const index=Math.floor(at/width),column=at%width,z=Math.min(n-t,width-column);
    const v=table[index];
    assert(Number.isInteger(v)&&v>=0&&v<128&&z>0);
    yield {host:v>=64,at:(v%64)*width+column,src:t,z};
    t+=z;at+=z;
  }
}

export async function openBanks(device,root,model,hash,guard,packet,expected){
  assert.equal(model.hashAlgorithm,'blake3');
  assert.equal(model.shards.length,282);
  const table=readTable(packet,expected),U=GPUBufferUsage,{queue}=device;
  function buffer(size,label,usage=U.STORAGE|U.COPY_DST|U.COPY_SRC){
    const b=device.createBuffer({size,label,usage});
    assert.equal(b.size,size);
    return b;
  }
  const list=model.shards.map(()=>[]);
  let logical=0,hostCount=0,gpuCount=0,last=0;
  const tiers=table.map((permutation,i)=>{
    const positions=buffer(512,'physical indexes');
    queue.writeBuffer(positions,0,new Uint32Array(permutation));
    const host=[],gpu=[];
    for(const [j,field] of fields.entries()){
      const loc=model.tensors['model.layers.'+i+'.mlp.experts.'+field];
      const width=rows(i)[j];
      assert.equal(loc.shape[0],128);
      assert.equal(loc.size,128*width);
      const name=i+'/'+field;
      host.push(Buffer.allocUnsafe(64*width));
      gpu.push(buffer(64*width,name));
      let offset=0;
      for(const s of loc.spans??[loc]){
        list[s.shardIndex??s.shard].push({i,j,offset,width,start:s.offset,length:s.size});
        offset+=s.size;
      }
      assert.equal(offset,loc.size);
      logical+=offset;
    }
    return {positions,host,gpu};
  });
  assert.equal(logical,total*2);
  const source=createHash('sha256');
  const sequence=[];
  for(const [k,shard] of model.shards.entries()){
    guard();
    assert.equal(shard.index,k);
    const b=readFileSync(resolve(root,shard.filename));
    assert.equal(b.length,shard.size);
    assert.equal(hash(b).toString('hex'),shard.hash,'shard '+k);
    for(const {i,j,offset,width,start,length} of list[k]){
      const tier=tiers[i];
      for(const {host,at,src,z} of fragments(offset,length,width,table[i])){
        const pos=start+src;
        assert(pos+z<=b.length && !(z%4||at%4||pos%4));
        source.update(b.subarray(pos,pos+z));
        sequence.push({i,j,host,at,z});
        if(host){
          assert.equal(b.copy(tier.host[j],at,pos,pos+z),z);
          hostCount+=z;
        }else{
          queue.writeBuffer(tier.gpu[j],at,b.buffer,b.byteOffset+pos,z);
          gpuCount+=z;
          if(gpuCount-last>=48*1024*1024){
            queue.submit([]);await queue.onSubmittedWorkDone();last=gpuCount;guard();
          }
        }
      }
    }
  }
  queue.submit([]);await queue.onSubmittedWorkDone();
  assert.equal(hostCount,total);assert.equal(gpuCount,total);
  const original=source.digest('hex');
  // Validate the live buffers themselves against the streaming source digest.
  // Reuse a bounded readback scratch buffer, with no copy of a full layer.
  async function audit(){
    const t=performance.now(),h=createHash('sha256'),limit=32*1024*1024;
    const check=buffer(limit,'check rows',U.MAP_READ|U.COPY_DST);
    let record=[],count=0,bytes=0;
    let enc=device.createCommandEncoder();
    async function flush(){
      guard();
      let v;
      if(count){
        queue.submit([enc.finish()]);
        await check.mapAsync(GPUMapMode.READ,0,count);
        v=new Uint8Array(check.getMappedRange(0,count));bytes+=count;
      }
      for(const {host,i,j,at,z,to} of record)
        h.update(host?tiers[i].host[j].subarray(at,at+z):v.subarray(to,to+z));
      if(count)check.unmap();
      count=0;record=[];enc=device.createCommandEncoder();
    }
    try{
      for(const r of sequence){
        if(!r.host && count+r.z>limit)await flush();
        record.push({...r,to:count});
        if(!r.host){
          enc.copyBufferToBuffer(tiers[r.i].gpu[r.j],r.at,check,count,r.z);
          count+=r.z;
        }
      }
      await flush();
      assert.equal(h.digest('hex'),original);
      assert.equal(bytes,total);
      return {digest:original,bytes,scratch:limit,ms:performance.now()-t};
    }finally{check.destroy();}
  }
  const stage=rows(0).map((r,j)=>buffer(28*r,'prompt rows '+j));
  assert(rows(20).every((w,j)=>14*w<=stage[j].size));
  const arena=sum(stage.map(x=>x.size));
  assert.equal(arena,125411328);
  assert(total+arena<=7962624000);
  const indices=buffer(8192*4,'packed prompt routes');
  const staging=buffer(8192*4,'prompt ids',U.MAP_READ|U.COPY_DST);
  const bytes=total+arena+indices.size+staging.size+24*512;
  assert(bytes<7962624000);
  return {table,tiers,original,stage,indices,staging,audit,arena,bytes,hostCount,gpuCount,
    destroy(){
      stage.forEach(q=>q.destroy());indices.destroy();staging.destroy();
      for(const b of tiers){b.gpu.forEach(q=>q.destroy());b.positions.destroy();}
    }};
}
