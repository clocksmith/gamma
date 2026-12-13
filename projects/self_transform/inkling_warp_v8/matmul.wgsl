// One 64-lane workgroup computes a single output dot product.
@group(0) @binding(0) var<storage,read> codes:array<u32>;
@group(0) @binding(1) var<storage,read> scales:array<f32>;
@group(0) @binding(2) var<storage,read> key:array<vec2f>;
@group(0) @binding(3) var<storage,read_write> dst:array<f32>;
var<workgroup> sums:array<f32,64>;
@compute @workgroup_size(64)
fn project(@builtin(workgroup_id) group:vec3u,@builtin(local_invocation_index) lane:u32){
 let r=group.x;
 let t=group.y;
 var v=0.0;
 for(var i=lane;i<1536u;i+=64u){
   let w=bitcast<i32>(codes[1536u*r+i]);
   let q=vec2f(f32((w<<16u)>>16u),f32(w>>16u));
   v+=dot(q,key[1536u*t+i]);
 }
 sums[lane]=v;
 for(var k=32u;k>0u;k=k>>1u){
   workgroupBarrier();
   if(lane<k){sums[lane]+=sums[lane+k];}
 }
 workgroupBarrier();
 if(lane==0u){dst[t*2304u+r]=sums[0]*scales[r];}
}
