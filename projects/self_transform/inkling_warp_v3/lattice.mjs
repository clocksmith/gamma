// IQ02 includes the decisions that depend on logits downstream of both edits.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {inflateRawSync} from 'node:zlib';

const checksum = data => createHash('sha256').update(data).digest().subarray(0,16);
const valid = p => p.length<=512 && p.subarray(-16).equals(checksum(p.subarray(0,-16)));

export function compile(choice) {
  const old = Buffer.from(choice.packet,'hex');
  assert(valid(old) && old.subarray(0,4).toString()==='IT01');
  const meta = Buffer.alloc(31);
  let b=0;
  for(const triplet of choice.positions){
    assert.equal(triplet.length,3);
    assert.equal(triplet[0][0],0);
    for(const [j,,v] of triplet){
      assert(Number.isInteger(v) && v>=0 && v<200058);
      for(let i=0;i<18;i++,b++) meta[b>>3]|=((v>>i)&1)<<(b&7);
    }
  }
  assert.equal(b,216);
  choice.positions.forEach((r,i)=>{
    assert(r[1][0]>0 && r[1][0]<255);
    meta[27+i]=r[1][0];
  });
  const body=Buffer.concat([Buffer.from('IQ02'),old.subarray(4,-16),meta]);
  const p=Buffer.concat([body,checksum(body)]);
  assert(p.length<=512);
  return p;
}

export function decode(p, pin) {
  assert(valid(p) && p.subarray(0,4).toString()==='IQ02');
  assert.equal(p.subarray(8,24).toString('hex'),pin.slice(0,32));
  assert.deepEqual([...p.subarray(4,8)],[1,22,23,4]);
  const [system,examples]=JSON.parse(inflateRawSync(p.subarray(24,-47)));
  assert.equal(examples.length,4);
  const meta=p.subarray(-47,-16);
  let b=0;
  return examples.map(([user,target],i)=>{
    const contrasts=[];
    for(let k=0;k<3;k++){
      let v=0;
      for(let j=0;j<18;j++,b++) v|=((meta[b>>3]>>(b&7))&1)<<j;
      assert(v<200058);
      contrasts.push(v);
    }
    return {messages:[{role:'system',content:system},{role:'user',content:user}],
            target,mid:meta[27+i],contrasts};
  });
}

export function lattice(w, width) {
  assert(Number.isInteger(width) && width>0 && w.length%width===0);
  const q = new Int16Array(w.length), scale=new Float32Array(w.length/width);
  for(let i=0;i<w.length;i+=width){
    let m=0;
    for(let j=i;j<i+width;j++) m=Math.max(m,Math.abs(w[j]));
    assert(Number.isFinite(m) && m>0);
    scale[i/width]=m/16384;
    const s=scale[i/width];
    assert(s>0);
    for(let j=i;j<i+width;j++){
      const z=Math.round(w[j]/s);
      assert(Math.abs(z)<=16384);
      q[j]=z;
    }
  }
  return {q,scale,width};
}

// Preflight every entry before writing any. Never clip, wrap or store an undo delta.
export function change({q,scale,width},delta,factor,sign) {
  assert(delta.length===q.length && Math.abs(sign)===1 && Number.isFinite(factor));
  let count=0,max=0;
  for(let pass=0;pass<2;pass++){
    for(let i=0;i<q.length;i+=width){
      const c=factor/scale[i/width];
      for(let j=i;j<i+width;j++){
        const d=Math.round(c*delta[j]);
        const x=q[j]+sign*d;
        if(pass===0){
          if(!(x>=-32768 && x<=32767)) throw RangeError('unrepresentable integer');
          if(d) count++;
          max=Math.max(max,Math.abs(x));
        }else q[j]=x;
      }
    }
  }
  assert(count>0);
  return {count,max};
}
