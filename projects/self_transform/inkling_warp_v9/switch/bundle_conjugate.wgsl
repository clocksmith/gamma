// i32 products are bounded by 4096*32768 except the unsigned cubic below.
@group(0) @binding(0) var<storage,read_write> codes:array<u32>;
@group(0) @binding(1) var<storage,read> pairs:array<i32>;
@group(0) @binding(2) var<storage,read> rows:array<i32>;
@group(0) @binding(3) var<storage,read> waves:array<i32>;
@group(0) @binding(4) var<storage,read_write> bad:atomic<u32>;

fn rnd(x:i32,m:i32)->i32 {return sign(x)*((abs(x)+m/2)/m);}
fn beta(a:i32)->i32{
 let h=u32(abs(a));
 let d=268435456u+h*h;
 // h <= 1024, numerator <= 2282225664. Subtract the rounded correction.
 return sign(a)*i32(2u*h-(2u*h*h*h+(d-1u)/2u)/d);
}
fn checked(x:i32)->i32{
 if(x < -32768 || x>32767){atomicStore(&bad,1u);return 0;}
 return x;
}
fn lift(i:u32,write:bool){
 let stride=u32(pairs[0]);
 let r=i/stride;
 if(r>=2304u){return;}
 let offset=1u+27u*(i%stride);
 let idx=r*1536u+u32(pairs[offset]);
 let u=rows[r];
 let word=bitcast<i32>(codes[idx]);
 var x=(word<<16u)>>16u;
 var y=word>>16u;
 for(var k=0u;k<u32(pairs[offset+1u]);k++){
   let j=offset+2u+5u*k;
 let dx=rnd(pairs[j+1u]*u,4096);
 let dy=rnd(pairs[j+2u]*u,4096);
 let a=rnd(pairs[j+3u]*u,4096);
 let b=beta(a);
 let g=rnd(pairs[j+4u]*u,4096);
 if(pairs[j]==0){
   x=checked(x-rnd(a*y,16384));y=checked(y+rnd(b*x,16384));x=checked(x-rnd(a*y,16384));
   y=checked(y+rnd(g*waves[(x>>6u)&255],4096));
   x=checked(x+dx);y=checked(y+dy);
 }else{
   x=checked(x-dx);y=checked(y-dy);
   y=checked(y-rnd(g*waves[(x>>6u)&255],4096));
   x=checked(x+rnd(a*y,16384));y=checked(y-rnd(b*x,16384));x=checked(x+rnd(a*y,16384));
 }
 }
 if(write){codes[idx]=(bitcast<u32>(x)&65535u)|(bitcast<u32>(y)<<16u);}
}
@compute @workgroup_size(128)
fn pre(@builtin(global_invocation_id) id:vec3u){lift(id.x,false);}
@compute @workgroup_size(128)
fn commit(@builtin(global_invocation_id) id:vec3u){
 if(atomicLoad(&bad)==0u){lift(id.x,true);}
}
