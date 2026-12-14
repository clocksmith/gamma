import fs from 'node:fs';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
import {generated,validate,connect} from './device12.mjs';
import {key,hex,suffix,tree,hash,constants,decode,sites,width,compile} from './parse12.mjs';

const read=x=>fs.readFileSync(x);
const report=rec=>console.log(JSON.stringify(rec));
const args=process.argv.slice(2);
assert(args.length===2 && ['host','software'].includes(args[0]));
const home=path.resolve(args[1]);
const expected=JSON.parse(read(home+'/expected.json'));
const cycle=read('cycle.inc');
const shader=read('pair12.wgsl');
const hashShader=read('merkle_sha256.wgsl');
const cal=constants(cycle);
assert.equal(cal.length,1280);
for(let x=-128;x<128;x++){
  const a=Math.abs(x)/1024;
  const v=Math.sign(x)*Math.floor((32768*a)/(1+a*a)+.5);
  assert(cal[1152+x]===v);
}

function old(label,folder,site) {return read(home+'/'+folder+'/'+label+'.'+site+'.bin')}
function prefs(name,info){
  const packets={};
  for(const id of info.labels){
    packets[id]=read(home+'/'+name+'/'+id+'.bin');
    decode(packets[id]);
  }
  return packets;
}
function current(p,word) {return [...word].map(q=>p[q])}
function trees(name,label,rows){
  return sites.map(site=>tree(Buffer.concat([old(label,name,site),suffix(site,rows)])));
}

const clean=prefs('clean',expected.clean);
for(const [folder,info] of Object.entries(expected)){
  const p=prefs(folder,info);
  let oldseq=[];
  for(const label of ['',...info.order]){
    const seq=current(p,label);
    if(!info.error || !label)assert.deepEqual(trees(folder,label,16),info.roots[key(seq)]);
    if(oldseq.length || label){
      const {wanted,payload}=compile(oldseq,seq);
      for(const file of payload.values())assert.equal(file.length,4+9988*file.readUInt32LE(0));
      oldseq=wanted;
    }
  }
}
for(const [pos,value] of [[16,32],[17,3],[17,20],[18,9],[19,200],[0,0],[8,0],[5,0],[10004,11]]){
  const c=Buffer.from(clean.A);
  c[pos]=value;
  hash(c.subarray(0,-32)).copy(c,c.length-32);
  assert.throws(()=>decode(c));
}
assert.throws(()=>compile([],[clean.A,clean.A]));
assert.throws(()=>compile([],[]));
assert.throws(()=>decode(clean.A.subarray(0,-1)));
const inactive=Buffer.from(clean.E);
inactive[16+4+384]=1;
hash(inactive.subarray(0,-32)).copy(inactive,inactive.length-32);
assert.throws(()=>decode(inactive));
const one=Buffer.from(clean.A);
const frozen=compile([],[one]);
one[288]^=1;
assert.deepEqual(frozen.wanted[0],clean.A);
report({event:'host',sine:hex(cycle),shader:hex(shader),levels:cal.length});
if(args[0]==='host')process.exit(0);

assert.equal(process.env.VK_ICD_FILENAMES,'/usr/share/vulkan/icd.d/lvp_icd.json');
assert.equal(process.env.VK_DRIVER_FILES,process.env.VK_ICD_FILENAMES);
const base=path.resolve(process.env.WEBGPU_DIR);
const loader=path.resolve(process.env.DOPPLER_DIR,'src/gpu/weight-buffer.js');
assert.equal(hex(read(loader)),'dd7337d2124c64a87b176c3da98113e39a6a906fafa607363842a22f9fe7d844');
assert.equal(JSON.parse(read(base+'/package.json')).version,'0.4.0');
const {globals,create}=await import(pathToFileURL(base+'/index.js'));
Object.assign(globalThis,globals);
const {createWeightBuffer,isWeightBuffer}=await import(pathToFileURL(loader));
const gpu=create(['backend=vulkan']);
const adapter=await gpu.requestAdapter();
assert(adapter);
const ad=adapter.info;
assert(ad.isFallbackAdapter || /llvmpipe|lavapipe|software/i.test([ad.description,ad.architecture,ad.device].join(' ')));
const device=await adapter.requestDevice();
const U=GPUBufferUsage;
const rows=16;
let unrecovered=[];
device.addEventListener('uncapturederror',err=>{unrecovered.push(err.error.message)});
async function fixture(name,badTarget=false){
  const info=expected[name];
  const p=prefs(name,info);
  const roots=new Map(Object.entries(info.roots));
  const recorded=[];
  const fields=new Map(sites.map(id=>{
    const name2='model.layers.'+id+'.self_attn.o_proj.linear.weight';
    const b=device.createBuffer({size:4*rows*width,usage:U.COPY_SRC|U.COPY_DST|U.STORAGE});
    const values=old('',name,id);
    device.queue.writeBuffer(b,0,values);
    values.fill(0);
    const w=createWeightBuffer(b,'f32','row',[rows,width],name2);
    assert(isWeightBuffer(w));
    return [id,w];
  }));
  let idle=true;
  const checkIdle=()=>idle;
  let api;
  let states=0,changed=0;
  const tmp=device.createBuffer({size:rows*width*4,usage:U.MAP_READ|U.COPY_DST});
  try{
    const usage=U.STORAGE|U.COPY_SRC;
    validate(fields,rows,usage);
    const original=fields.get(11);
    for(const w of [{...original,dtype:'f16'},{...original,layout:'column'},
        {...original,shape:[1,width]},{...original,materializations:{...original.materializations,f16:{}}}]){
      fields.set(11,w);
      assert.throws(()=>validate(fields,rows,usage));
    }
    fields.set(11,original);
    if(badTarget)roots.set(key([p.A]),['00'.repeat(32),'00'.repeat(32),'00'.repeat(32)]);
    const cfg={device,weights:fields,expected:roots,checkIdle,shader,hashShader,cycle};
    await assert.rejects(connect(cfg));
    api=await generated(cfg,rows);
    if(badTarget){
      await assert.rejects(api.move([p.A]),/incorrect GPU digest/);
      assert.throws(()=>api.state());
      report({event:'poison',rejected:true});
      return;
    }
    idle=false;
    await assert.rejects(api.move([Object.values(p)[0]]));
    idle=true;
    for(const request of info.order){
      const target=info.error?'':request;
      const q=current(p,request);
      const m=await api.move(q);
      assert.equal(m.code,info.error);
      assert.deepEqual(m.trees,roots.get(key(current(p,target))));
      assert.equal(api.state(),key(current(p,target)));
      for(const [site,w] of fields){
        const enc=device.createCommandEncoder();
        enc.copyBufferToBuffer(w.buffer,0,tmp,0,tmp.size);
        device.queue.submit([enc.finish()]);
        await tmp.mapAsync(GPUMapMode.READ);
        try{
          const view=Buffer.from(tmp.getMappedRange());
          const exact=old(target,name,site);
          if(!view.equals(exact))throw new Error('CPU and device differ at '+site+' in '+target);
          assert.equal(tree(Buffer.concat([view,suffix(site,rows)])),m.trees[sites.indexOf(site)]);
          changed+=view.length;
        }finally{tmp.unmap()}
      }
      recorded.push({request,...m});
      states++;
    }
    report({event:'compared',name,states,bytes:changed,workspace:api.resident,returnBytes:api.returnBytes,
      expectedBytes:api.refs,startup_ms:api.startup_ms,recorded});
  }finally{
    if(api)api.dispose();
    tmp.destroy();
    for(const w of fields.values())w.buffer.destroy();
  }
}
try{
  for(const name of ['clean','overflow','nan'])await fixture(name);
  await fixture('clean',true);
  await device.queue.onSubmittedWorkDone();
  assert.deepEqual(unrecovered,[]);
  report({event:'finished',fallback:ad.isFallbackAdapter,adapter:ad.description,arch:ad.architecture});
}finally{device.destroy()}
