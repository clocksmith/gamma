// Temporary matrices, row IDs and bindings belong to one single-reader worker.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {divide} from './divide.mjs';

export async function runtime(device,bank,guard){
  const {queue}=device, U=GPUBufferUsage;
  const make=async name=>{
    const module=device.createShaderModule({code:readFileSync('part-'+name+'.wgsl','utf8')});
    return device.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'main'}});
  };
  const pipelines={nvfp4:await make('nvfp4'),mxfp8:await make('mxfp8'),router:await make('router')};
  // Never overwrite a uniform referenced by an unsubmitted command.
  const params=new Map();
  function uniform(key){
    const s=key.join(',');
    if(!params.has(s)){
      const u=device.createBuffer({label:'partition shape',size:32,usage:U.UNIFORM|U.COPY_DST});
      queue.writeBuffer(u,0,new Uint32Array(key));
      params.set(s,u);
    }
    return params.get(s);
  }
  const selector=device.createBuffer({label:'router shape',size:16,usage:U.UNIFORM|U.COPY_DST});
  const settings=new Uint32Array([1,128,8,0]);new Float32Array(settings.buffer)[3]=8;
  queue.writeBuffer(selector,0,settings);
  function dispatch(rec,name,values,x,y){
    const p=pipelines[name];
    const bind=device.createBindGroup({layout:p.getBindGroupLayout(0),entries:values.map(
      (buffer,binding)=>({binding,resource:{buffer}}))});
    if(rec){rec.recordDispatch(p,bind,[x,y,1],'st15_'+name);return;}
    const e=device.createCommandEncoder(),pass=e.beginComputePass();
    pass.setPipeline(p);pass.setBindGroup(0,bind);pass.dispatchWorkgroups(x,y);
    pass.end();queue.submit([e.finish()]);
  }
  let v,h;
  const reset=()=>{
    v={prompt:0,tail:0,inputs:0,totalRoutes:0,resident:0,miss:0,moved:0,groups:0,upload:0,
       idsToDevice:0,idsToHost:0,ms:0};
    h=createHash('sha256');
  };
  function select(rec,layer,logits,bias,idx,weights){
    dispatch(rec,'router',[selector,logits,bias,idx,weights,bank.tiers[layer].positions],1,1);
  }
  async function process(rec,moe,idx,n,restricted,x,y,a,z,amax,denom,swiglu){
    const i=moe.studyLayer,{host,gpu}=bank.tiers[i];
    const mode=moe.gateUpProj.format;
    assert.equal(mode,i<20?'nvfp4':'mxfp8');
    assert.equal(mode,moe.downProj.format);
    assert.equal(moe.gateUpProj.rowInterleaved,true);
    assert.equal(moe.downProj.rowInterleaved,false);
    const run=async (fields,indices,count)=>{
      const mul=(d,input,output,cols,out)=>{
        const values=[uniform([n,8,cols,out,d,1-d,0,0]),input,fields[d*2],fields[1+d*2]];
        if(mode==='nvfp4')values.push(amax[d],denom[d]);
        dispatch(rec,mode,[...values,indices,output],out,count);
      };
      // The dense intermediate contains only the routes in this group.
      mul(0,x,y,2304,2304);
      await swiglu(count);
      mul(1,a,z,1152,2304);
    };
    v.totalRoutes+=n*8;
    if(restricted){
      assert.equal(n,1);
      v.tail++;v.resident+=8;
      await run(gpu,idx,8);
      return;
    }
    const start=performance.now(),size=32*n;
    assert(n>0&&n<=1024);
    const stage=bank.staging;
    if(rec){
      rec.getEncoder().copyBufferToBuffer(idx,0,stage,0,size);
      rec.submitPartial();
    }else{
      const e=device.createCommandEncoder();
      e.copyBufferToBuffer(idx,0,stage,0,size);
      queue.submit([e.finish()]);
    }
    await stage.mapAsync(GPUMapMode.READ,0,size);
    const ids=new Uint32Array(stage.getMappedRange(0,size).slice(0));
    stage.unmap();
    h.update(new Uint8Array(ids.buffer));
    v.prompt++;v.inputs+=n;v.idsToHost+=size;
    const groups=divide(i,ids,bank.table[i]);
    let count=0;
    for(const g of groups){
      // Submit all readers of the staged fields before writing another group.
      const k=g.ids.length;
      count+=k;v.groups++;
      v.idsToDevice+=k*4;
      queue.writeBuffer(bank.indices,0,new Uint32Array(g.ids));
      const isCold=g.hostRows.length>0;
      if(isCold){
        v.miss+=k;
        v.moved+=g.hostRows.length;
        let batch=0;
        for(const [j,data] of host.entries()){
          const width=data.length/64;
          assert(width*g.hostRows.length<=bank.stage[j].size);
          for(const [dst,src] of g.hostRows.entries()){
            queue.writeBuffer(bank.stage[j],dst*width,data.buffer,data.byteOffset+src*width,width);
            v.upload+=width;batch+=width;
            if(batch>=48*1024*1024){
              queue.submit([]);await queue.onSubmittedWorkDone();guard();batch=0;
            }
          }
        }
      }else v.resident+=k;
      // All writes precede the submissions using these addresses.
      await run(isCold?bank.stage:gpu,bank.indices,k);
      if(rec)rec.submitPartial();
    }
    assert.equal(count,n*8);
    guard();
    v.ms+=performance.now()-start;
  }
  function stats(){
    assert(v.miss+v.resident===v.totalRoutes && v.idsToHost===v.idsToDevice);
    return {...v,order:h.copy().digest('hex'),uniformBytes:16+params.size*32};
  }
  return {select,process,stats,reset,destroy(){
    selector.destroy();for(const q of params.values())q.destroy();
  }};
}
