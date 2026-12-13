// Each thread owns a pair of signed 16-bit codes and their FP16 view.
struct Command { gain:f32, direction:i32, writeMode:u32, rows:u32 }
@group(0) @binding(0) var<storage,read_write> codes:array<u32>;
@group(0) @binding(1) var<storage,read_write> view16:array<u32>;
@group(0) @binding(2) var<storage,read> scales:array<f32>;
@group(0) @binding(3) var<storage,read> terms:array<f32>;
@group(0) @binding(4) var<uniform> cmd:Command;
@group(0) @binding(5) var<storage,read_write> bad:atomic<u32>;

@compute @workgroup_size(128)
fn edit(@builtin(global_invocation_id) idx: vec3u){
  let i=idx.x;
  let row=i/1536u;
  if(row>=cmd.rows){return;}
  let col=(i%1536u)*2u;
  let scale=scales[row];
  let x=bitcast<i32>(codes[i]);
  let q=vec2i((x<<16u)>>16u,x>>16u);
  var sum=vec2f(0.0);
  for(var j=0u;j<8u;j++){
    let offset=j*(cmd.rows+3072u);
    let k=offset+cmd.rows+col;
    sum+=terms[offset+row]*vec2f(terms[k],terms[k+1u]);
  }
  let delta=floor(sum*(cmd.gain/scale)+vec2f(0.5));
  if(!all(abs(delta)<=vec2f(65535.0))){atomicStore(&bad,1u);return;}
  let next=q+cmd.direction*vec2i(delta);
  let val=vec2f(next)*scale;
  if(any(next<vec2i(-32768)) || any(next>vec2i(32767)) || !all(abs(val)<=vec2f(65504.0))){
    atomicStore(&bad,1u);return;
  }
  if(cmd.writeMode==0u){return;}
  codes[i]=(bitcast<u32>(next.x)&65535u)|(bitcast<u32>(next.y)<<16u);
  view16[i]=pack2x16float(val);
}
