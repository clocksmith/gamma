// Routing still happens in Doppler on all 128 experts. The full local bank
// consumes its unmodified top eight. Keep a copy of the IDs only for grading.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';

export function recorder(stage){
  let current=0,hash,total;
  function reset(){
    assert.equal(current,0);
    hash=createHash('sha256');total=0;
  }
  function record(encoder,idx,n){
    const size=32*n;
    assert(n>0&&n<=1024&&current+size<=stage.size);
    encoder.copyBufferToBuffer(idx,0,stage,current,size);
    current+=size;
  }
  async function flush(){
    assert(current>0);
    await stage.mapAsync(GPUMapMode.READ,0,current);
    const a=new Uint32Array(stage.getMappedRange(0,current));
    for(const id of a)assert(id<128);
    hash.update(new Uint8Array(a.buffer,a.byteOffset,a.byteLength));
    stage.unmap();total+=current;current=0;
  }
  function order(n){
    assert.equal(current,0);assert.equal(total,32*n);
    return hash.copy().digest('hex');
  }
  return {reset,record,flush,order};
}

export async function runtime(device,bank,guard){
  const {queue}=device,U=GPUBufferUsage;
  async function make(name){
    const module=device.createShaderModule({code:readFileSync('part-'+name+'.wgsl','utf8')});
    return device.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'main'}});
  }
  const pipelines={nvfp4:await make('nvfp4'),mxfp8:await make('mxfp8')};
  const params=new Map();
  function uniform(key){
    const s=key.join(',');
    if(!params.has(s)){
      const u=device.createBuffer({label:'local shape',size:32,usage:U.UNIFORM|U.COPY_DST});
      queue.writeBuffer(u,0,new Uint32Array(key));
      params.set(s,u);
    }
    return params.get(s);
  }
  const stage=device.createBuffer({size:8192*48*32,label:'order check',usage:U.MAP_READ|U.COPY_DST});
  const trace=recorder(stage);
  let inputs,prompt;
  function reset(){trace.reset();inputs=prompt=0;}
  function select(){throw Error('Only the original Inkling router is valid here');}
  async function process(rec,moe,idx,n,restricted,x,y,a,z,amax,denom,swiglu){
    assert.equal(restricted,false);
    const i=moe.studyLayer,{gpu}=bank.tiers[i];
    const mode=moe.gateUpProj.format,p=pipelines[mode];
    assert.equal(mode,i<20?'nvfp4':'mxfp8');
    assert.equal(mode,moe.downProj.format);
    assert.equal(moe.gateUpProj.rowInterleaved,true);
    assert.equal(moe.downProj.rowInterleaved,false);
    const enc=rec?rec.getEncoder():device.createCommandEncoder();
    trace.record(enc,idx,n);
    if(!rec)queue.submit([enc.finish()]);
    const mul=(d,input,output,cols,out)=>{
      const values=[uniform([n,8,cols,out,d,1-d,0,0]),input,gpu[d*2],gpu[1+d*2]];
      if(mode==='nvfp4')values.push(amax[d],denom[d]);
      values.push(idx,output);
      const bind=device.createBindGroup({layout:p.getBindGroupLayout(0),entries:values.map(
        (buffer,binding)=>({binding,resource:{buffer}}))});
      if(rec){rec.recordDispatch(p,bind,[out,8*n,1],'local_'+mode);return;}
      const e=device.createCommandEncoder(),pass=e.beginComputePass();
      pass.setPipeline(p);pass.setBindGroup(0,bind);pass.dispatchWorkgroups(out,8*n);
      pass.end();queue.submit([e.finish()]);
    };
    mul(0,x,y,2304,2304);
    await swiglu(8*n);
    mul(1,a,z,1152,2304);
    prompt++;inputs+=n;
    if(prompt%48===0)guard();
  }
  function stats(){
    return {inputs,prompt,totalRoutes:8*inputs,resident:8*inputs,order:trace.order(inputs),
      groups:prompt,upload:0,tail:0,idsToHost:32*inputs,uniformBytes:params.size*32};
  }
  return {select,process,stats,reset,flush:trace.flush,destroy(){
    stage.destroy();for(const q of params.values())q.destroy();
  }};
}
