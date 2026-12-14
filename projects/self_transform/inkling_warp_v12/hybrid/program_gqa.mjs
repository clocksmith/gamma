// GQA-specific instruction encoder. Every row key stays local to its operation.
import assert from 'node:assert/strict';
import {key,hash,hex,sites} from './parse12.mjs';
export {key,hex,constants,suffix,sites,width,height} from './parse12.mjs';
const stride=1348;
export const commands=4+14*stride;

export function decode(raw){
  assert(Buffer.isBuffer(raw)&&raw.length===4092);
  assert.equal(raw.subarray(0,4).toString('hex'),'47533132');
  assert.equal(raw[4],1);
  assert.equal(raw[5],3);
  assert.equal(raw.readUInt16LE(6),4092);
  assert.equal(raw.subarray(8,16).toString('hex'),'ddc09c8c476cdecd');
  assert(raw.subarray(-32).equals(hash(raw.subarray(0,-32))));
  return sites.map((site,j)=>{
    const at=16+j*stride;
    const [id,axis,mode,shift]=raw.subarray(at,at+4);
    assert(id===site && axis<=1 && mode<=4 && shift<=5);
    const fields=raw.subarray(at+4,at+stride);
    assert(fields.subarray(288,384).every(x=>x<128));
    for(const i of [[0,1,2],[1,2],[0],[],[]][mode]){
      for(let x=384+i;x<fields.length;x+=5)assert.equal(fields[x],0);
    }
    return {flags:mode+(axis<<4)+(shift<<12),fields};
  });
}

export function compile(current,next){
  assert(Array.isArray(next)&&next.length<=7&&next.every(x=>x instanceof Uint8Array));
  const wanted=next.map(x=>Buffer.from(x));
  assert.equal(new Set(wanted.map(hex)).size,wanted.length);
  let first=0;
  while(first<current.length&&first<wanted.length&&current[first].equals(wanted[first]))first++;
  assert(first<current.length||first<wanted.length);
  const ops=current.slice(first).reverse().map(p=>[decode(p),256])
    .concat(wanted.slice(first).map(p=>[decode(p),0]));
  assert(ops.length>=1&&ops.length<=14);
  const payload=new Map(sites.map((id,index)=>{
    const batch=Buffer.alloc(4+stride*ops.length);
    batch.writeUInt32LE(ops.length);
    for(const [i,[triple,inverse]] of ops.entries()){
      const record=triple[index];
      batch.writeUInt32LE(record.flags|inverse,4+i*stride);
      record.fields.copy(batch,8+i*stride);
    }
    return [id,batch];
  }));
  return {wanted,payload};
}
