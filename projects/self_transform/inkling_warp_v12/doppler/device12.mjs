/* Private reference runner for Doppler row-major WeightBuffers.
   The session owner serializes inference, state changes and cache invalidation. */
import assert from 'node:assert/strict';
import { key,hex,constants,compile,suffix,sites,width,height,commands } from './parse12.mjs';

const pins = [
  'a1860b256ce65ba8683bb1e43be21fc56a6a906fafa607363842a22f9fe7d844',
  '3637bd8c8341035e900c120c0e7727d89eb9c8a8f594e41b33dbc130fe01b23c'
];

const bytesOf = b => Buffer.isBuffer(b)?b:Buffer.from(b.buffer,b.byteOffset,b.byteLength);

export function validate(weights,rows,usage) {
  assert(weights instanceof Map && weights.size===3);
  const refs=new Set();
  const fields=sites.map(site=>{
    const name='model.layers.'+site+'.self_attn.o_proj.linear.weight';
    const w=weights.get(site);
    assert(w && w.label===name && w.dtype==='f32' && w.layout==='row');
    assert.deepEqual(w.shape,[rows,width]);
    assert.deepEqual(Object.keys(w.materializations),['f32']);
    assert(w.materializations.f32.buffer===w.buffer && w.materializations.f32.layout==='row');
    assert((w.buffer.usage & usage)===usage && w.buffer.mapState==='unmapped');
    assert(w.buffer.size===4*rows*width && !refs.has(w.buffer));
    assert(!w.metadata?.storageEncoding);
    refs.add(w.buffer);
    return w.buffer;
  });
  return fields;
}

async function initialize(option,rows) {
  const {device,weights,expected,checkIdle,shader,hashShader,cycle}=option;
  const start=performance.now();
  assert(Number.isInteger(rows) && rows>0 && rows<=height);
  assert(typeof checkIdle==='function' && checkIdle()===true);
  const usage=GPUBufferUsage;
  const store=usage.STORAGE|usage.COPY_SRC;
  const fields=validate(weights,rows,store);
  const roots=new Map([...expected].map(([id,arr])=>{
    assert(arr.length===3 && arr.every(x=>typeof x==='string' && /^[a-f0-9]{64}$/.test(x)));
    return [id,[...arr]];
  }));
  assert(roots.has(''));
  assert.equal(hex(shader),pins[0]);
  assert.equal(hex(hashShader),pins[1]);
  const table=constants(cycle);
  const resources=[];
  let alive=false, pending=false, current=[];
  const cleanup=()=>{alive=false;for(const b of resources)b.destroy();resources.length=0};
  try{
    const make=(size,flags,init)=>{
      const item=device.createBuffer({size,usage:flags|(init?usage.COPY_DST:0)});
      resources.push(item);
      if(init)device.queue.writeBuffer(item,0,bytesOf(init));
      return item;
    };
    const pipe=async (module,entryPoint)=>device.createComputePipelineAsync({
        layout:'auto',compute:{module,entryPoint}});
    const transform=device.createShaderModule({code:shader.toString()});
    const merge=device.createShaderModule({code:hashShader.toString()});
    for(const m of [transform,merge]){
      const issues=(await m.getCompilationInfo()).messages.filter(q=>q.type==='error');
      if(issues.length)throw new Error(issues.map(e=>e.message).join('\n'));
    }
    const [pre,commit,hash]=await Promise.all([
      pipe(transform,'preflight'),pipe(transform,'commit'),pipe(merge,'hash')]);
    const lut=make(table.byteLength,usage.STORAGE,table);
    const problem=make(4,store|usage.COPY_DST);
    const returnBytes=4+32*sites.length;
    const staging=make(returnBytes,usage.COPY_DST|usage.MAP_READ);
    const bind=(pipeline,buffers)=>device.createBindGroup({
      layout:pipeline.getBindGroupLayout(0),
      entries:buffers.map((buffer,binding)=>({binding,resource:{buffer}}))});
    const data=new Map();
    const count=Math.ceil((4*rows*width+16)/2560);
    // One common scratch pair. No second numerical weight buffer.
    const nodes=[make(32*count,store),make(32*count,store)];
    const levels=[0,count];
    while(levels.at(-1)>2)levels.push(Math.ceil(levels.at(-1)/2));
    const sizes=levels.map(n=>make(4,usage.UNIFORM,Uint32Array.of(n)));
    for(const [idx,site] of sites.entries()){
      const word=fields[idx];
      const actions=make(commands,usage.STORAGE|usage.COPY_DST);
      const tag=make(16,usage.STORAGE,suffix(site,rows));
      const links=[word,actions,lut,problem];
      const passes=levels.map((n,k)=>{
        const src=k===0?word:nodes[(k+1)%2], dest=nodes[k%2];
        const nthreads=k===0?count:Math.ceil(n/2);
        return {group:bind(hash,[src,tag,dest,sizes[k]]),n:Math.ceil(nthreads/64),dest};
      });
      data.set(site,{actions,pre:bind(pre,links),commit:bind(commit,links),passes});
    }
    const stamp=(encoder,pipeline,group,n)=>{
      const pass=encoder.beginComputePass();
      pass.setPipeline(pipeline);
      pass.setBindGroup(0,group);
      pass.dispatchWorkgroups(n);
      pass.end();
    };
    const submit=async payload=>{
      const encoder=device.createCommandEncoder();
      encoder.clearBuffer(problem);
      for(const [site,p] of payload)device.queue.writeBuffer(data.get(site).actions,0,p);
      // All sites finish the dry pass before the first possible numerical write.
      for(const [pipeline,stage] of [[pre,'pre'],[commit,'commit']]){
        for(const [site] of payload)stamp(encoder,pipeline,data.get(site)[stage],rows*6);
      }
      encoder.copyBufferToBuffer(problem,0,staging,0,4);
      for(const [i,site] of sites.entries()){
        const seq=data.get(site).passes;
        for(const {group,n} of seq)stamp(encoder,hash,group,n);
        encoder.copyBufferToBuffer(seq.at(-1).dest,0,staging,4+i*32,32);
      }
      device.queue.submit([encoder.finish()]);
      await staging.mapAsync(GPUMapMode.READ);
      let snapshot;
      try{snapshot=Buffer.from(new Uint8Array(staging.getMappedRange()))}finally{staging.unmap()}
      const code=snapshot.readUInt32LE(0);
      return {code,trees:sites.map((_,i)=>snapshot.subarray(4+i*32,36+i*32).toString('hex'))};
    };
    const before=await submit(new Map());
    assert.equal(before.code,0);
    assert.deepEqual(before.trees,roots.get(''));
    alive=true;
    const check=()=>{
      assert(alive && !pending && checkIdle()===true,'no idle lease or poisoned session');
      const present=validate(weights,rows,store);
      assert(fields.every((b,i)=>b===present[i]),'buffer replaced');
    };
    const api={
      startup_ms:performance.now()-start,
      resident:resources.reduce((a,b)=>a+b.size,0),
      refs:roots.size*96,returnBytes,rows,
      state(){check();return key(current)},
      async move(packets){
        const t0=performance.now();
        check();
        const {wanted,payload}=compile(current,packets);
        const next=key(wanted);
        assert(roots.has(next),'unregistered target');
        pending=true;
        const t1=performance.now();
        device.pushErrorScope('validation');
        try{
          let stats,fault;
          try{stats=await submit(payload)}
          finally{fault=await device.popErrorScope()}
          if(fault)throw new Error(fault.message);
          assert.equal(checkIdle(),true);
          assert.deepEqual(stats.trees,roots.get(stats.code?key(current):next),'incorrect GPU digest');
          if(!stats.code)current=wanted;
          return {...stats,parse_ms:t1-t0,total_ms:performance.now()-t0,
            upload:[...payload.values()].reduce((s,v)=>s+v.length,0),
            active:current.reduce((s,x)=>s+x.length,0)};
        }catch(e){alive=false;throw e}
        finally{pending=false}
      },
      dispose(){
        assert(!pending);
        if(alive)assert(!current.length,'undo required');
        cleanup();
      }
    };
    return Object.freeze(api);
  }catch(e){cleanup();throw e}
}

export function connect(options){
  return initialize(options,height);
}

// Deliberately separate. Never use for a product activation.
export function generated(options,rows){
  assert(rows===16);
  return initialize(options,rows);
}
