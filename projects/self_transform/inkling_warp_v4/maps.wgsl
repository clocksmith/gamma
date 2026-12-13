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
