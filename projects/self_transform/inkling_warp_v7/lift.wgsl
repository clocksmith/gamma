// One worker owns one adjacent column pair, so both halves share a word.
@group(0) @binding(0) var<storage, read_write> weights: array<u32>;
@group(0) @binding(1) var<storage, read> program: array<u32>;
@group(0) @binding(2) var<storage, read> phase: array<i32>;
@group(0) @binding(3) var<storage, read> direction: array<i32>;
@group(0) @binding(4) var<storage, read_write> overflow: atomic<u32>;

fn idx(u:u32) -> i32 {return select(i32(u),32767-i32(u),u>=32768u);}
fn code(k:i32) -> u32 {return u32(select(k,32767-k,k<0));}
fn rn(n:i32,d:i32) -> i32 {return sign(n)*((abs(n)+d/2)/d);}
fn ok(x:i32) -> bool {return x>= -31744 && x<=31743;}
fn dx(y:i32,f:u32,g:i32) -> i32 {
 if(f==1u){return rn(g*phase[u32(rn(y,64)) & 255u],4096);}
 if(f==3u){return g;}
 return rn(g*y,16384);
}
fn dy(x:i32,f:u32,h:i32) -> i32 {
 if(f==1u){return rn(h*(4096-phase[u32(64+rn(x,64)) & 255u]),4096);}
 if(f==3u){return h;}
 return rn(h*x,16384);
}
@compute @workgroup_size(64)
fn lift(@builtin(global_invocation_id) id:vec3u){
 let r=id.x/32u;
 let j=(id.x%32u)*2u;
 let addr=r*1536u+program[j];
 let both=program[j+1u];
 let g=(bitcast<i32>(both<<16u)>>16u)*direction[r];
 let h=(bitcast<i32>(both)>>16u)*direction[r];
 let f=program[64];
 let inv=program[65]!=0u;
 let readword=weights[addr];
 var x=idx(readword&65535u);
 var y=idx(readword>>16u);
 var valid=ok(x)&&ok(y);
 if(!inv){
  x+=dx(y,f,g);valid=valid&&ok(x);
  y+=dy(x,f,h);valid=valid&&ok(y);
  if(f==2u){x+=dx(y,f,g);}
 }else{
  if(f==2u){x-=dx(y,f,g);valid=valid&&ok(x);}
  y-=dy(x,f,h);valid=valid&&ok(y);
  x-=dx(y,f,g);
 }
 if(!valid|| !ok(x)|| !ok(y)){atomicStore(&overflow,1u);return;}
 if(program[66]!=0u){weights[addr]=code(x)|(code(y)<<16u);}
}
