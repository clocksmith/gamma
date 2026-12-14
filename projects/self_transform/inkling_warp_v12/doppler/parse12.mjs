import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

export const width = 3072;
export const height = 2304;
export const sites = [11,17,23];
export const hash = x => createHash('sha256').update(x).digest();
export const hex = x => hash(x).toString('hex');
export const commands = (1+14*2497)*4;
export const key = a => a.map(hex).join('.');
const shapes = [[24,24],[2304,1536],[96,96],[384,384],[768,768],[2304,384]];
const tag = 'ddc09c8c476cdecd';
const cycle = '0b615484942421b296c6a1f7fdf80afd3cab2ae292a06a97a8c6244aab607ab6';
assert.equal(new Uint8Array(Uint32Array.of(1).buffer)[0],1);

export function constants(bytes) {
  assert.equal(hex(bytes),cycle);
  const lut = bytes.toString().split(',').filter(x=>x.trim()).map(Number);
  assert.equal(lut.length,1024);
  for(let i=-128;i<128;i++){
    const x = 16n * BigInt(Math.abs(i));
    const denom = 16384n**2n + x*x;
    const top = 2n * x * 16384n**2n;
    lut.push(Math.sign(i)*Number((top+denom/2n)/denom));
  }
  return Int32Array.from(lut);
}

export function decode(packet) {
  assert(Buffer.isBuffer(packet) && packet.length>=52 && packet.length<=120000);
  assert.equal(packet.subarray(0,4).toString('hex'),'434c3132');
  assert.equal(packet[4],1);
  assert.equal(packet.readUInt16LE(6),0);
  assert.equal(packet.subarray(8,16).toString('hex'),tag);
  assert(packet[5]>0 && packet[5]<=3);
  assert(packet.subarray(-32).equals(hash(packet.subarray(0,-32))));
  const result = new Map();
  let at = 16;
  for(let i=0;i<packet[5];i++){
    const site=packet[at++], kind=packet[at++], shift=packet[at++], layout=packet[at++];
    const axis=kind%4, mode=kind>>>2;
    assert(sites.includes(site) && !result.has(site));
    assert(axis<3 && mode<5 && shift<=5 && layout<shapes.length);
    const [n,p]=shapes[layout];
    assert(at+n+5*p<=packet.length-32);
    const values=Buffer.alloc(9984);
    for(let r=0;r<height;r++)values[r]=packet[at+Math.floor(r*n/height)];
    at+=n;
    const zero=[[0,1,2],[1,2],[0],[],[]][mode];
    for(let u=0;u<p;u++)for(const j of zero)assert.equal(packet[at+5*u+j],0);
    for(let j=0;j<1536;j++){
      const point=at+5*Math.floor(j*p/1536);
      packet.copy(values,2304+5*j,point,point+5);
    }
    at+=5*p;
    result.set(site,{flags:mode+(axis<<4)+(shift<<12),values});
  }
  assert.equal(at,packet.length-32);
  return result;
}

export function compile(current,request) {
  assert(Array.isArray(request) && request.length<=7 && request.every(x=>x instanceof Uint8Array));
  const wanted=request.map(x=>Buffer.from(x));
  assert.equal(new Set(wanted.map(hex)).size,wanted.length);
  let p=0;
  while(p<Math.min(current.length,wanted.length) && current[p].equals(wanted[p]))p++;
  assert(p<current.length || p<wanted.length);
  const ops=new Map(sites.map(site=>[site,[]]));
  for(const [order,inverse] of [[current.slice(p).reverse(),true],[wanted.slice(p),false]]){
    for(const item of order){
      for(const [site,step] of decode(item)){
        ops.get(site).push({flags:step.flags+(inverse?256:0),values:step.values});
      }
    }
  }
  const payload = new Map();
  for(const [site,steps] of ops){
    if(!steps.length)continue;
    const b=Buffer.alloc(4+steps.length*9988);
    assert(b.length<=commands);
    b.writeUInt32LE(steps.length);
    for(const [i,step] of steps.entries()){
      b.writeUInt32LE(step.flags,4+i*9988);
      step.values.copy(b,8+i*9988);
    }
    payload.set(site,b);
  }
  return {wanted,payload};
}

export function suffix(site,rows) {
  const tag=Buffer.alloc(16);
  tag.write('CL12');
  for(const [i,q] of [site,rows,width].entries())tag.writeUInt32LE(q,4+4*i);
  return tag;
}

export function tree(data) {
  let hashes=[];
  for(let k=0;k<data.length;k+=2560)hashes.push(hash(data.subarray(k,k+2560)));
  while(hashes.length>1){
    const next=[];
    for(let j=0;j<hashes.length;j+=2)next.push(hash(Buffer.concat([hashes[j],hashes[j+1]??hashes[j]])));
    hashes=next;
  }
  return hashes[0].toString('hex');
}
