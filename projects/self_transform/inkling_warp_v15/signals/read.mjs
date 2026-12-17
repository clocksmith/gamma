// The packet is data. Only the caller's preapproved catalog can authorize it.
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';

const size=2304;
export const stride=4*size*6;
export const fields=['supported','responsive','disclosed','completed'];
export const kinds=['keep','odds','terminal','concat','difference','early','early_terminal'];
const widths=[0,0,1,6,6,6,1];
const digest=b=>createHash('sha256').update(b).digest('hex');
const finite=v=>{assert(Number.isFinite(v));return v;};

function load(input,id,field,catalog) {
  assert(Buffer.isBuffer(input)&&input.length>=144&&input.length<=16384);
  const b=Buffer.from(input);
  assert.equal(b.subarray(0,4).toString(),'SGR1');
  const j=b[4],k=b[5],w=b[6];
  assert(k<kinds.length && j<4 && b[7]<4 && w===widths[k]);
  assert.equal(144+w*(4+size),b.length);
  assert.equal(fields[j],field);
  assert.equal(b.toString('hex',16,48),id.model);
  assert.equal(b.toString('hex',48,80),id.role);
  assert.equal(b.toString('hex',80,112),id.source);
  assert.equal(b.toString('hex',b.length-32),digest(b.subarray(0,-32)));
  assert.equal(digest(b),catalog);
  const intercept=finite(b.readFloatLE(8)),slope=finite(b.readFloatLE(12));
  const scales=Array.from({length:w},(_,i)=>finite(b.readFloatLE(112+4*i)));
  assert(scales.every(v=>v>0));
  const q=new Int8Array(b.buffer,b.byteOffset+112+4*w,w*size);
  return {j,k,field,w,intercept,slope,scales,q};
}

function unit(input,at){
  const raw=new Float32Array(input.buffer,input.byteOffset+at,stride/4);
  const result=new Float64Array(raw.length);
  for(let i=0;i<6;i++){
    let sq=0;
    const off=i*size;
    for(let j=0;j<size;j++){const a=raw[off+j];sq+=a*a;}
    const n=Math.sqrt(finite(sq));
    assert(n>0);
    for(let j=0;j<size;j++)result[off+j]=raw[off+j]/n;
  }
  return result;
}

// Construct one instance per reviewed draft. An early-only program needs one
// stored token. Full programs can use each decision's own six captured states.
export function attachToDraft(bytes,margins,identity) {
  assert(Buffer.isBuffer(bytes)&&bytes.byteOffset%4===0);
  const limited=bytes.length===stride;
  assert((limited||bytes.length===4*stride) && margins.length===(limited?1:4));
  const frozen=Buffer.from(bytes);
  const scores=margins.map(finite);
  const id={...identity},live=new Map(),cache=new Map();
  function evaluate({k,j,w,intercept,slope,scales,q}){
    const src=k>=5?0:j;
    let v=intercept+slope*(src===j?scores[j]:0);
    if(w){
      if(!cache.has(src))cache.set(src,unit(frozen,src*stride));
      const a=cache.get(src);
      for(let i=0;i<w;i++){
        const off=(w===1?5:i)*size;
        const subtract=(k===4||k===5)&&i>0;
        let s=0;
        for(let d=0;d<size;d++){
          const x=a[off+d]-(subtract?a[off+d-size]:0);
          s+=x*q[i*size+d];
        }
        v+=scales[i]*s;
      }
    }
    return finite(v);
  }
  return Object.freeze({
    attach(field,packet,expected){
      const spec=load(packet,id,field,expected);
      if(limited)assert(spec.k>=5||spec.j===0);
      live.set(field,spec);
    },
    detach(field){return live.delete(field);},
    inspect(){
      return Object.fromEntries(fields.filter(k=>live.has(k)).map(k=>[k,evaluate(live.get(k))]));
    },
    clear(){live.clear();cache.clear();}
  });
}
