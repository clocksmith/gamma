// Signed offsets never wrap. Inverse uses exactly the same rounding rule.
fn bump(d:i32,b:i32)->i32{
  return d + d*b/(4*(2048+abs(b)));
}
fn exchange(q:i32,d:i32)->i32{
  let w=max(1,abs(d));
  let i=q+32768;
  let j=i/(2*w);
  if(d==0 || (j+1)*2*w>65536){return q;}
  return select(q-w,q+w,(i/w)%2==0);
}
fn transform(q:vec2i,d:vec2i,kind:u32,s:i32)->vec2i{
  var a=q.x;
  var b=q.y;
  if(kind==1u){
    if(s==1){
      a+=bump(d.x,b);
      b+=bump(d.y,a);
    }else{
      b-=bump(d.y,a);
      a-=bump(d.x,b);
    }
    return vec2i(a,b);
  }
  if(kind==2u){return vec2i(exchange(a,d.x),exchange(b,d.y));}
  if(kind==3u){
    let x=select(d.y,d.x,abs(d.x)>=abs(d.y));
    let angle=clamp(f32(x)/2048.0,-0.25,0.25);
    let h=-tan(0.5*angle);
    let t=sin(angle);
    a+=s*i32(floor(h*f32(b)+0.5));
    b+=s*i32(floor(t*f32(a)+0.5));
    a+=s*i32(floor(h*f32(b)+0.5));
    return vec2i(a,b);
  }
  return q+s*d;
}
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
  let k=cmd.rows+col;
  let sum=terms[row]*vec2f(terms[k],terms[k+1u]);
  let delta=floor(sum*(cmd.gain/scale)+vec2f(0.5));
  if(!all(abs(delta)<=vec2f(4096.0))){atomicStore(&bad,1u);return;}
  let next=transform(q,vec2i(delta),cmd.writeMode>>1u,cmd.direction);
  let val=vec2f(next)*scale;
  if(any(next<vec2i(-32768)) || any(next>vec2i(32767)) || !all(abs(val)<=vec2f(65504.0))){
    atomicStore(&bad,1u);return;
  }
  if((cmd.writeMode&1u)==0u){return;}
  codes[i]=(bitcast<u32>(next.x)&65535u)|(bitcast<u32>(next.y)<<16u);
  view16[i]=pack2x16float(val);
}
