// One local owner. Accept immutable byte arrays only from this build's registry.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {sha} from './rivals.mjs';

export function inspect(data,hash,model,kernel) {
  assert(Buffer.isBuffer(data) && data.length===12740,'skill size');
  assert.equal(sha(data),hash,'skill identity');
  assert.equal(sha(data.subarray(0,-32)),data.subarray(-32).toString('hex'),'checksum');
  assert.equal(data.toString('hex',0,4),'53313650');
  assert.equal(data.toString('hex',4,36),model,'checkpoint identity');
  assert.equal(data.toString('hex',36,68),kernel,'shader identity');
  const vec=Float32Array.from(new Int8Array(data.buffer,data.byteOffset+100,12032));
  const gains=Array.from({length:48},(_,s)=>{
    const row=new Float32Array(4);
    for(let j=0;j<3;j++)row[j]=data.readFloatLE(12132+4*(3*s+j));
    assert(row.every(Number.isFinite));
    return row;
  });
  return {vec,gains};
}

export async function switchboard(device,identity,log,registryHash) {
  const manifest=readFileSync('registry.json');
  assert.equal(sha(manifest),registryHash);
  const {model,kernel,skills,sets}=JSON.parse(manifest);
  assert.equal(identity,'sha256:'+model);
  const source=readFileSync('rank1.wgsl','utf8');
  assert.equal(sha(source),kernel);
  const p=await device.createComputePipelineAsync({layout:'auto',
    compute:{module:device.createShaderModule({code:source}),entryPoint:'main'}});
  const layout=p.getBindGroupLayout(0);
  const ref=name=>'sha256:'+skills[name];
  const files=new Map(Object.keys(skills).map(name=>[ref(name),name]));
  const legal=new Set(Object.values(sets).map(names=>names.map(ref).join()));
  const resources=new Set();
  let current=[],ids=[],seen=Array(48).fill(0),applied=[];
  function upload(data,type) {
    const buf=device.createBuffer({size:data.byteLength,usage:type|GPUBufferUsage.COPY_DST});
    resources.add(buf);
    device.queue.writeBuffer(buf,0,data);
    return buf;
  }
  async function clear(){
    try {await device.queue.onSubmittedWorkDone();}
    finally {
      for(const buf of resources)buf.destroy();
      resources.clear();current=[];ids=[];
    }
  }
  function resolve(adapters) {
    const keys=adapters.map(a=>a.identity);
    assert(legal.has(keys.join()) && keys.every(k=>files.has(k)), 'unapproved skill set');
    return keys;
  }
  async function bind(adapters){
    const start=performance.now(),keys=resolve(adapters);
    if(!keys.length){
      if(!ids.length)return;
      const prev=ids;
      await clear();
      log('unbound',{ids:prev,ms:performance.now()-start});
      return;
    }
    assert(!ids.length && !resources.size);
    // Validate the entire set before the first upload. Nothing writes base weights.
    const parts=keys.map(k=>inspect(readFileSync(files.get(k)+'.bin'),k.slice(7),model,kernel));
    try {
      current=parts.map(({vec,gains})=>({
        vector:upload(vec,GPUBufferUsage.STORAGE),
        rows:gains.map(g=>g.some(x=>x!==0)?upload(g,GPUBufferUsage.UNIFORM):null)
      }));
      ids=keys;
      await device.queue.onSubmittedWorkDone();
      const bytes=[...resources].reduce((sum,b)=>sum+b.size,0);
      log('bound',{ids,bytes,ms:performance.now()-start});
    }catch(error){await clear();throw error;}
  }
  function apply(rec,s,n,buffers) {
    seen[s]+=n;
    for(let k=0;k<current.length;k++){
      const {vector,rows}=current[k];
      if(!rows[s])continue;
      const group=device.createBindGroup({layout,entries:[...buffers,vector,rows[s]]
        .map((buffer,binding)=>({binding,resource:{buffer}}))});
      if(rec)rec.recordDispatch(p,group,[n,3,1],'inkling_pass');
      else{
        const enc=device.createCommandEncoder(),pass=enc.beginComputePass();
        pass.setPipeline(p);pass.setBindGroup(0,group);pass.dispatchWorkgroups(n,3,1);
        pass.end();device.queue.submit([enc.finish()]);
      }
      applied[k][s]+=n;
    }
  }
  function begin(adapters) {
    assert.deepEqual(ids,resolve(adapters));
    seen.fill(0);applied=ids.map(()=>Array(48).fill(0));
  }
  function usage(n){
    assert(seen.every(x=>x===n));
    for(const [i,{rows}] of current.entries())
      assert(rows.every((x,s)=>applied[i][s]===(x?n:0)));
    return {ids,counts:applied.map(row=>row.map(x=>x?1:0).join(''))};
  }
  const sample=readFileSync('write.bin'), h=skills.write;
  assert.throws(()=>inspect(sample,h,'0'.repeat(64),kernel),/checkpoint/);
  const broken=Buffer.from(sample);
  broken[111]^=1;
  assert.throws(()=>inspect(broken,h,model,kernel),/identity/);
  assert.throws(()=>resolve([{identity:'sha256:'+'0'.repeat(64)}]),/unapproved/);
  log('denied',{badModel:true,altered:true,unknown:true});
  function adapters(name){
    assert(Object.hasOwn(sets,name));
    return sets[name].map(k=>({identity:ref(k)}));
  }
  return {bind,adapters,apply,begin,usage,empty:()=>!ids.length&&!resources.size,clear};
}
