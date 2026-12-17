import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {chunks} from './bank.mjs';
import {recorder} from './routes.mjs';

// Exercise the entire address space and layer sizes without allocating weights.
const m={shards:[{size:0},{size:0}],tensors:{}};
const fields=['gate_up_proj','gate_up_proj_scale','down_proj','down_proj_scale'];
for(let i=0;i<24;i++) {
  const rows=i<20?[2*1152*1152,2304*144,1152*1152,1152*144]:[2304*2304,1152*144,2304*1152,576*144];
  for(let j=0;j<4;j++){
    const n=128*rows[j],a=4*(1+i+131*j);
    m.tensors['model.layers.'+i+'.mlp.experts.'+fields[j]]={shape:[128],size:n,
      spans:[{shard:0,offset:m.shards[0].size,size:a},{shardIndex:1,offset:m.shards[1].size,size:n-a}]};
    m.shards[0].size+=a;m.shards[1].size+=n-a;
  }
}
const {sizes,list}=chunks(m);
const at=sizes.map(x=>x.map(()=>0));
const where=[0,0];
for(const [k,parts] of list.entries())for(const r of parts){
  assert.equal(r.offset,at[r.i][r.j]);assert.equal(r.start,where[k]);
  assert(r.length>0 && r.length<=16*1024*1024);
  at[r.i][r.j]+=r.length;where[k]+=r.length;
}
assert.deepEqual(at,sizes);assert.deepEqual(where,m.shards.map(x=>x.size));
assert.equal(where[0]+where[1],15670444032);
const first=Object.values(m.tensors)[0];first.spans[0].size+=4;
assert.throws(()=>chunks(m));first.spans[0].size-=4;
m.shards[1].size-=4;assert.throws(()=>chunks(m));
const path=process.argv[2];
if(path){
  const model=JSON.parse(readFileSync(path+'/manifest.json','utf8'));
  assert.deepEqual(chunks(model).sizes,sizes);
}

// Splitting by token or layer must not change any bytes of the route digest.
globalThis.GPUMapMode={READ:1};
const stage={size:8192*48*32};
const buf=new Uint8Array(stage.size);
stage.mapAsync=async()=>{};
stage.unmap=()=>{};
stage.getMappedRange=(start,n)=>buf.slice(start,start+n).buffer;
const encoder={copyBufferToBuffer(a,start,b,offset,n){
  assert.equal(b,stage);assert.equal(start,0);assert.equal(n,a.byteLength);
  buf.set(a,offset);
}};
const rs=recorder(stage);rs.reset();
const truth=createHash('sha256');
let n=0;
for(const size of [64,64,3,1,2]){
  for(let layer=0;layer<48;layer++){
    const ids=Uint32Array.from({length:size*8},(_,t)=>(t*37+layer*11)%128);
    const raw=new Uint8Array(ids.buffer);
    rs.record(encoder,raw,size);truth.update(raw);n+=size;
    assert.throws(()=>rs.order(n));
  }
  await rs.flush();assert.equal(rs.order(n),truth.copy().digest('hex'));
}
rs.reset();assert.throws(()=>rs.order(n));
const fail=new Uint32Array(8);fail[6]=128;
rs.record(encoder,new Uint8Array(fail.buffer),1);
await assert.rejects(rs.flush());
console.log('all 96 fields and route traces passed');
