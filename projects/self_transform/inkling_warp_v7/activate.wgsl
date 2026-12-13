// Parameters: normalized magnitude, common scale, family, then triples.
@group(0) @binding(0) var<storage, read_write> a:array<f32>;
@group(0) @binding(1) var<storage, read> p:array<f32>;
@compute @workgroup_size(32)
fn couple(@builtin(global_invocation_id) id:vec3u){
 let j=id.x%32u;
 let row=id.x/32u;
 let col=u32(p[3u+3u*j]);
 let k=row*3072u + 2u*col;
 let u=p[0];
 let g=p[1]*p[4u+3u*j];
 let h=p[1]*p[5u+3u*j];
 var x=a[k];
 var y=a[k+1u];
 if(p[2]>0.0){
   x+=g*u*sin(y/u);
   y+=h*u*(1.0-cos(x/u));
 }else{
   x+=g*y;
   y+=h*x;
 }
 a[k]=x;a[k+1u]=y;
}
