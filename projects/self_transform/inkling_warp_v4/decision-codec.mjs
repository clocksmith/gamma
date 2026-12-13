import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const digest=x=>createHash('sha256').update(x).digest().subarray(0,16);
const unit=x=>{const n=Math.sqrt(x.reduce((a,b)=>a+b*b,0));assert(n>0);return x.map(v=>v/n)};
export function compile(arrays,pin,kind,targetId,competitorId){
  const body=Buffer.alloc(36+2*112*2);
  body.write('LP04');body[4]=kind;body[5]=22;body[6]=23;body[7]=112;
  Buffer.from(pin,'hex').copy(body,8,0,16);
  body.writeFloatLE(.125,24);body.writeUInt32LE(targetId,28);body.writeUInt32LE(competitorId,32);
  const stats=[];
  for(const [l,terms] of arrays.entries()){
    const key=unit(Float64Array.from({length:3072},(_,i)=>terms.reduce((a,k)=>a+k[i],0)));
    const ix=Array.from(key.keys()).sort((a,b)=>Math.abs(key[b])-Math.abs(key[a])||a-b).slice(0,112);
    const max=Math.abs(key[ix[0]]);
    for(const [j,i] of ix.entries()){
      const q=Math.max(1,Math.round(8*Math.abs(key[i])/max));
      body.writeUInt16LE(i|((q-1)<<12)|((key[i]<0?1:0)<<15),36+224*l+2*j);
    }
    stats.push({energy:ix.reduce((a,i)=>a+key[i]**2,0),
      spaced:key.reduce((a,x,i)=>a+(i%27===0&&i<112*27?x*x:0),0),key});
  }
  const packet=Buffer.concat([body,digest(body)]);
  const d=unpack(packet,pin);
  for(const [l,s] of stats.entries()){
    s.cosine=s.key.reduce((a,x,i)=>a+x*d.keys[l][i],0);delete s.key;
  }
  return {packet,stats};
}
export function unpack(p,pin){
  assert(p.length===500 && digest(p.subarray(0,-16)).equals(p.subarray(-16)));
  assert.equal(p.toString('ascii',0,4),'LP04');
  assert.equal(p.toString('hex',8,24),pin.slice(0,32));
  assert(p[4]<=3 && p[5]===22 && p[6]===23 && p[7]===112);
  const gain=p.readFloatLE(24),a=p.readUInt32LE(28),b=p.readUInt32LE(32);
  assert(gain===.125&&a<200058&&b<200058&&a!==b);
  const keys=[0,1].map(l=>{
    const v=new Float32Array(3072);
    for(let j=0;j<112;j++){
      const x=p.readUInt16LE(36+l*224+j*2),i=x&4095;
      assert(i<3072&&v[i]===0);
      v[i]=(x&32768?-1:1)*(1+((x>>12)&7));
    }
    return unit(v);
  });
  return {keys,gain,a,b,kind:p[4]};
}
