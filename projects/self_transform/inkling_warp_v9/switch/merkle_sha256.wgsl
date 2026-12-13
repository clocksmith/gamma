// Inputs are little-endian storage words. Tree nodes are SHA-256 byte strings.
@group(0) @binding(0) var<storage,read> data:array<u32>;
@group(0) @binding(1) var<storage,read> scales:array<u32>;
@group(0) @binding(2) var<storage,read_write> outbuf:array<u32>;
@group(0) @binding(3) var<uniform> count:u32;
const iv=array<u32,8>(0x6a09e667u,0xbb67ae85u,0x3c6ef372u,0xa54ff53au,0x510e527fu,0x9b05688cu,0x1f83d9abu,0x5be0cd19u);
const k=array<u32,64>(0x428a2f98u,0x71374491u,0xb5c0fbcfu,0xe9b5dba5u,0x3956c25bu,0x59f111f1u,0x923f82a4u,0xab1c5ed5u,0xd807aa98u,0x12835b01u,0x243185beu,0x550c7dc3u,0x72be5d74u,0x80deb1feu,0x9bdc06a7u,0xc19bf174u,0xe49b69c1u,0xefbe4786u,0x0fc19dc6u,0x240ca1ccu,0x2de92c6fu,0x4a7484aau,0x5cb0a9dcu,0x76f988dau,0x983e5152u,0xa831c66du,0xb00327c8u,0xbf597fc7u,0xc6e00bf3u,0xd5a79147u,0x06ca6351u,0x14292967u,0x27b70a85u,0x2e1b2138u,0x4d2c6dfcu,0x53380d13u,0x650a7354u,0x766a0abbu,0x81c2c92eu,0x92722c85u,0xa2bfe8a1u,0xa81a664bu,0xc24b8b70u,0xc76c51a3u,0xd192e819u,0xd6990624u,0xf40e3585u,0x106aa070u,0x19a4c116u,0x1e376c08u,0x2748774cu,0x34b0bcb5u,0x391c0cb3u,0x4ed8aa4au,0x5b9cca4fu,0x682e6ff3u,0x748f82eeu,0x78a5636fu,0x84c87814u,0x8cc70208u,0x90befffau,0xa4506cebu,0xbef9a3f7u,0xc67178f2u);
fn rot(x:u32,n:u32)->u32{return (x>>n)|(x<<(32u-n));}
fn swap(x:u32)->u32{return ((x&255u)<<24u)|((x&65280u)<<8u)|((x>>8u)&65280u)|(x>>24u);}
@compute @workgroup_size(64)
fn hash(@builtin(global_invocation_id) id:vec3u){
 let leaf=count==0u;
 let start=id.x*640u;
 let total=arrayLength(&data)+arrayLength(&scales);
 if(leaf && start>=total){return;}
 if(!leaf && id.x*2u>=count){return;}
 let n=select(16u,min(640u,total-start),leaf);
 let blocks=(n+17u)/16u;
 var state=iv;
 for(var blk=0u;blk<blocks;blk++){
  var w:array<u32,16>;
  for(var t=0u;t<16u;t++){
    let off=16u*blk+t;
    var m=0u;
    if(off<n){
      if(leaf){
        if(start+off<arrayLength(&data)){m=swap(data[start+off]);}
        else{m=swap(scales[start+off-arrayLength(&data)]);}
      }else{
        m=swap(data[8u*min(count-1u,2u*id.x+off/8u)+off%8u]);
      }
    }else if(off==n){m=0x80000000u;}
    else if(off==16u*blocks-1u){m=32u*n;}
    w[t]=m;
  }
  var a=state[0];var b=state[1];var c=state[2];var d=state[3];
  var e=state[4];var f=state[5];var g=state[6];var h=state[7];
  for(var t=0u;t<64u;t++){
    let i=t&15u;
    if(t>=16u){
      let x=w[(i+1u)&15u];let y=w[(i+14u)&15u];
      w[i]+=(rot(x,7u)^rot(x,18u)^(x>>3u))+w[(i+9u)&15u]+(rot(y,17u)^rot(y,19u)^(y>>10u));
    }
    let p=h+(rot(e,6u)^rot(e,11u)^rot(e,25u))+((e&f)^((~e)&g))+k[t]+w[i];
    let q=(rot(a,2u)^rot(a,13u)^rot(a,22u))+((a&b)^(a&c)^(b&c));
    h=g;g=f;f=e;e=d+p;d=c;c=b;b=a;a=p+q;
  }
  state[0]+=a;state[1]+=b;state[2]+=c;state[3]+=d;
  state[4]+=e;state[5]+=f;state[6]+=g;state[7]+=h;
 }
 for(var j=0u;j<8u;j++){outbuf[8u*id.x+j]=swap(state[j]);}
}
