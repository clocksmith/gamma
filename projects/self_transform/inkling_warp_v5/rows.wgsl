// One thread per packed pair of f16 values. Two disjoint transpositions.
// The verifier copies only the four affected rows, never an undo log.
@group(0) @binding(0) var<storage,read_write> w:array<u32>;
@group(0) @binding(1) var<storage,read> cmd:array<u32>;
@group(0) @binding(2) var<storage,read_write> inspection:array<u32>;
@compute @workgroup_size(128)
fn rows(@builtin(global_invocation_id) gid:vec3u) {
  let i=gid.x;
  if(i>=2304u){return;}
  let j=i/1152u*2u;
  let col=i%1152u;
  let a=cmd[j]*1152u+col;
  let b=cmd[j+1u]*1152u+col;
  let x=w[a];
  let y=w[b];
  if(cmd[4]==1u){w[a]=y;w[b]=x;}
  else{inspection[j*1152u+col]=x;inspection[(j+1u)*1152u+col]=y;}
}
