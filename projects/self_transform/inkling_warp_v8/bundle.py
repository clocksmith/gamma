"""Generate a second two-dispatch kernel from identical per-pair arithmetic."""
from pathlib import Path
shader=Path("lift.wgsl").read_text()
math=shader[shader.index(" let dx="):shader.index(" if(write)")]
for line in (' let word=bitcast<i32>(codes[idx]);',' var x=(word<<16u)>>16u;',' var y=word>>16u;'):
    assert math.count(line)==1
    math=math.replace(line+'\n','')
math=math.replace('pairs[220]','pairs[j]')
body="""fn lift(i:u32,write:bool){
 let stride=u32(pairs[0]);
 let r=i/stride;
 if(r>=2304u){return;}
 let offset=1u+17u*(i%stride);
 let idx=r*1536u+u32(pairs[offset]);
 let u=rows[r];
 let word=bitcast<i32>(codes[idx]);
 var x=(word<<16u)>>16u;
 var y=word>>16u;
 for(var k=0u;k<u32(pairs[offset+1u]);k++){
   let j=offset+2u+5u*k;
"""
Path('bundle.wgsl').write_text(shader[:shader.index('fn lift(')]+body+math+' }\n'+shader[shader.index(' if(write)'):])
src=Path('device.mjs').read_text().replace("read('lift')","read('bundle')").replace('Int32Array(221)','Int32Array(2245)')
src=src[:src.index(' async function change')]+""" async function change(edits){
   assert(!busy&&edits.length>0&&edits.length<=3);
   const start=performance.now();
   const groups=new Map();
   for(const {p,undo} of edits){
     assert(typeof undo==='boolean');
     for(const [k,...c] of decode(Buffer.from(p),pin,rows)){
       if(!groups.has(k))groups.set(k,[]);
       groups.get(k).push([+undo,...c]);
     }
   }
   const words=new Int32Array(1+17*groups.size);words[0]=groups.size;
   let i=1;
   for(const [k,ops] of groups){
     assert(ops.length<=3);
     words.set([k,ops.length,...ops.flat()],i);
     i+=17;
   }
"""+src[src.index('   busy=true;'):]
Path('bundled.mjs').write_text(src.replace('H*K/128','H*groups.size/128'))
