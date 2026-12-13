import {createHash} from 'node:crypto';
import {brotliCompressSync,brotliDecompressSync} from 'node:zlib';
import assert from 'node:assert/strict';

const digest=b=>createHash('sha256').update(b).digest().subarray(0,16);
export function encode(pin, first, rows, gains) {
  assert([17,22].includes(first) && rows.length===4 && gains.length===2);
  const header=Buffer.alloc(56);
  header.write('IQ03'); header[4]=first; header[5]=23;
  Buffer.from(pin,'hex').copy(header,6,0,16);
  gains.forEach((x,i)=>{assert(Number.isFinite(x)&&x>0);header.writeFloatLE(x,22+4*i)});
  const sys=rows[0].messages[0].content;
  let k=0;
  const support=rows.map(({messages,target,mid,ids},i)=>{
    assert.equal(sys,messages[0].content);
    assert(Number.isInteger(mid)&&mid>0&&mid<255 && ids.length===2);
    header[30+i]=mid;
    for(const id of ids){
      assert(Number.isInteger(id)&&id>=0&&id<200058);
      for(let j=0;j<18;j++,k++)header[34+(k>>3)]|=((id>>j)&1)<<(k&7);
    }
    const user=JSON.parse(messages[1].content);
    assert.equal(JSON.stringify(user),messages[1].content);
    return [user,target];
  });
  const body=Buffer.concat([header.subarray(0,52),brotliCompressSync(Buffer.from(JSON.stringify([sys,support])))]);
  return Buffer.concat([body,digest(body)]);
}
export function decode(pin,p){
  assert(p.length<=512 && p.length>68 && digest(p.subarray(0,-16)).equals(p.subarray(-16)));
  assert(p.toString('ascii',0,4)==='IQ03' && p[5]===23 && [17,22].includes(p[4]));
  assert.equal(p.toString('hex',6,22),pin.slice(0,32));
  const [sys,examples]=JSON.parse(brotliDecompressSync(p.subarray(52,-16),{maxOutputLength:8192}));
  const gains=[p.readFloatLE(22),p.readFloatLE(26)];
  assert(gains.every(v=>Number.isFinite(v)&&v>0)&&examples.length===4);
  let k=0;
  const rows=examples.map(([user,target],i)=>{
    const ids=[0,0];
    for(let a=0;a<2;a++)for(let j=0;j<18;j++,k++)ids[a]|=((p[34+(k>>3)]>>(k&7))&1)<<j;
    assert(ids.every(v=>v<200058) && p[30+i]>0);
    return {messages:[{role:'system',content:sys},{role:'user',content:JSON.stringify(user)}],target,mid:p[30+i],ids};
  });
  return {layers:[p[4],23],gains,rows};
}

// Compute ||sum_j u_j v_j^T||_F via the two small Gram matrices.
export function frobenius(terms){
  function dot(x,y){let d=0;for(let i=0;i<x.length;i++)d+=x[i]*y[i];return d}
  let s=0;
  for(const [u,v] of terms)for(const [a,b] of terms)s+=dot(u,a)*dot(v,b);
  assert(s>0 && Number.isFinite(s));
  return Math.sqrt(s);
}
