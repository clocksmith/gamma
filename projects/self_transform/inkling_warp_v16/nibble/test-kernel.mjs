// Native source and candidate are validated using Dawn's CPU-only null backend.
import {strict as assert} from 'node:assert';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';

const [base,trial,full,dawn] = process.argv.slice(2);
const sha=x=>createHash('sha256').update(x).digest('hex');
const root=folder=>resolve(folder,'worker/doppler');
const read=(folder,path)=>readFileSync(join(root(folder),path),'utf8');
const manifest=folder=>Object.fromEntries(read(folder,'closure.sha256').trimEnd().split('\n').map(x=>x.split('  ').reverse()));
const src=manifest(base), alt=manifest(full);
assert.equal(sha(read(base,'closure.sha256')),'f490ae16ee70e59c9ec84ad3ca51e4b094cbf372b054960b729bc658e1e00339');
assert.equal(read(trial,'closure.sha256'),read(full,'closure.sha256'));
assert.deepEqual(Object.keys(src),Object.keys(alt));
assert.deepEqual(Object.keys(src).filter(k=>src[k]!==alt[k]),['part-mxfp8.wgsl','part-nvfp4.wgsl']);
const f=new Float32Array(1), u=new Uint32Array(f.buffer);
function bits(a){f[0]=a;return u[0];}
function four(c){
  const m=c&7;
  return (((c&8)<<28)|((m>=2?252+m:252*m)<<22))>>>0;
}
function eight(c){
  const m=c&127;
  const normal=(960+m)<<20, small=bits(m/512);
  return (((c&128)<<24)|(m===127?0x7fc00000:(m>=8?normal:small)))>>>0;
}
function exact4(c){
  return bits((c&8?-1:1)*[0,.5,1,1.5,2,3,4,6][c&7]);
}
function exact8(c){
  const sign=(c&128)?-1:1, m=c&127, e=m>>3, a=m&7;
  if(m===127)return sign<0?0xffc00000:0x7fc00000;
  return bits(sign*(e===0?a*2**-9:(1+a/8)*2**(e-7)));
}
for(let i=0;i<16;++i)assert.equal(four(i),exact4(i));
for(let i=0;i<256;++i)assert.equal(eight(i),exact8(i));
const {create,globals}=await import(pathToFileURL(resolve(dawn)));
Object.assign(globalThis,globals);
const gpu=create(['backend=null']), adapter=await gpu.requestAdapter();
assert(adapter);
const device=await adapter.requestDevice();
try{
  for(const [name,width,count]of [['part-nvfp4.wgsl',4,16],['part-mxfp8.wgsl',8,32]]){
    const oldCode=read(base,name), code=read(full,name);
    assert.equal(sha(code),alt[name]);
    assert.equal(sha(oldCode),src[name]);
    assert.equal(code.slice(code.indexOf('        acc = fma(')),oldCode.slice(oldCode.indexOf('        acc = fma(')));
    assert.equal(code.slice(code.indexOf('@compute'),code.indexOf('        var block_dot')),
                 oldCode.slice(oldCode.indexOf('@compute'),oldCode.indexOf('        var block_dot')));
    const words=Array.from(code.matchAll(/let w(\d+) = expert_weights\[\(byte_base >> 2u\) \+ (\d+)u\];/g));
    assert.equal(words.length,count*width/32);
    words.forEach((w,i)=>assert.deepEqual(w.slice(1).map(Number),[i,i]));
    const parts=Array.from(code.matchAll(/block_dot = fma\(input\[in_base \+ k_base \+ (\d+)u\], (decode_e2m1|decode_e4m3fn)\(\(w(\d+) >> (\d+)u\) & (\d+)u\), block_dot\);/g));
    assert.equal(parts.length,count);
    parts.forEach((p,i)=>assert.deepEqual(p.slice(1),[String(i),width===4?'decode_e2m1':'decode_e4m3fn',
      String(Math.floor(i*width/32)),String(i*width%32),String((1<<width)-1)]));
    // Every possible adjacent pair of bytes, in both positions of the u32.
    for(let k=0;k<65536;k++){
      const word=(k|((65535-k)<<16))>>>0;
      const b=Buffer.alloc(4);b.writeUInt32LE(word);
      for(let j=0;j<32/width;j++){
        const original=width===8?exact8(b[j]):exact4((b[j>>1]>>(4*(j%2)))&15);
        const [, , , ,shift, mask]=parts[j];
        const packed=(word>>>Number(shift))&Number(mask);
        assert.equal(width===8?eight(packed):four(packed),original);
      }
    }
    for(const text of [oldCode,code]){
      device.pushErrorScope('validation');
      const mod=device.createShaderModule({code:text});
      const info=await mod.getCompilationInfo();
      assert.deepEqual(info.messages.filter(x=>x.type==='error').map(x=>x.message),[]);
      await device.createComputePipelineAsync({layout:'auto',compute:{module:mod,entryPoint:'main',constants:{WORKGROUP_SIZE:64}}});
      const err=await device.popErrorScope();
      assert(!err,err?.message);
    }
    console.log(name,'two valid modules at width 64, 65536 packed word pairs checked');
  }
}finally{device.destroy();}
