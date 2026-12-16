// k independent rank-one terms in one command. The three inputs may differ.
@group(0) @binding(0) var<storage,read> q : array<f32>;
@group(0) @binding(1) var<storage,read> k : array<f32>;
@group(0) @binding(2) var<storage,read> v : array<f32>;
@group(0) @binding(3) var<storage,read_write> outQ : array<f32>;
@group(0) @binding(4) var<storage,read_write> outK : array<f32>;
@group(0) @binding(5) var<storage,read_write> outV : array<f32>;
@group(0) @binding(6) var<storage,read> coeff : array<f32>;
@group(0) @binding(7) var<uniform> gain : array<vec4<f32>,16>;
var<workgroup> partial : array<f32,256>;
const count=RANKu;
const lanes=256u/count;

@compute @workgroup_size(256)
fn main(@builtin(workgroup_id) w:vec3<u32>, @builtin(laneId_invocation_index) i:u32) {
    let f=w.y;
    let n=select(1024u,3072u,f==0u);
    let start=select(5376u+(f-1u)*3328u,0u,f==0u);
    let row=i/lanes;
    let laneId=i%lanes;
    let offset=row*12032u+start+n;
    var s=0.0;
    for(var j=laneId;j<2304u;j+=lanes) {
        let u=w.x*2304u+j;
        var a:f32;
        switch f {
          case 0u: {a=q[u];}
          case 1u: {a=k[u];}
          default: {a=v[u];}
        }
        s+=a*coeff[offset+j];
    }
    partial[i]=s;
    workgroupBarrier();
    for(var stride=lanes/2u;stride>0u;stride>>=1u) {
        if (laneId<stride) { partial[i]+=partial[i+stride]; }
        workgroupBarrier();
    }
    if(laneId==0u) { partial[i]*=gain[row][f]; }
    workgroupBarrier();
    for(var j=i;j<n;j+=256u) {
        let u=w.x*n+j;
        var dy=0.0;
        for(var r=0u;r<count;r++) {
            dy+=partial[r*lanes]*coeff[12032u*r+start+j];
        }
        switch f {
          case 0u: {outQ[u]+=dy;}
          case 1u: {outK[u]+=dy;}
          default: {outV[u]+=dy;}
        }
    }
}
