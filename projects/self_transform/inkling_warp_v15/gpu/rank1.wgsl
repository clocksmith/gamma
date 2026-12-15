// Same numerical path for zero gain and active coefficients.
// One group per row and projection. Q, K, V need not share their input.
@group(0) @binding(0) var<storage,read> q : array<f32>;
@group(0) @binding(1) var<storage,read> k : array<f32>;
@group(0) @binding(2) var<storage,read> v : array<f32>;
@group(0) @binding(3) var<storage,read_write> outQ : array<f32>;
@group(0) @binding(4) var<storage,read_write> outK : array<f32>;
@group(0) @binding(5) var<storage,read_write> outV : array<f32>;
@group(0) @binding(6) var<storage,read> coeff : array<f32>;
@group(0) @binding(7) var<uniform> gain : vec4<f32>;
var<workgroup> partial : array<f32,256>;

@compute @workgroup_size(256)
fn main(@builtin(workgroup_id) w:vec3<u32>, @builtin(local_invocation_index) i:u32) {
    let f = w.y;
    let n = select(1024u,3072u,f==0u);
    let offset = select(5376u+(f-1u)*3328u,0u,f==0u);
    var s = 0.0;
    for(var j=i;j<2304u;j+=256u) {
        let u=w.x*2304u+j;
        var a:f32;
        switch f {
          case 0u: {a=q[u];}
          case 1u: {a=k[u];}
          default: {a=v[u];}
        }
        s += a*coeff[offset+n+j];
    }
    partial[i]=s;
    workgroupBarrier();
    for(var stride=128u;stride>0u;stride>>=1u){
        if (i<stride) {partial[i] += partial[i+stride];}
        workgroupBarrier();
    }
    let a=partial[0]*gain[f];
    for(var j=i;j<n;j+=256u){
        let u=w.x*n+j;
        let dy=a*coeff[offset+j];
        switch f {
          case 0u: {outQ[u]+=dy;}
          case 1u: {outK[u]+=dy;}
          default: {outV[u]+=dy;}
        }
    }
}
