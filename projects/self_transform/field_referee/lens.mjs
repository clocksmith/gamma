// A diagnostic readout of the pass-end residuals, never an intermediate model answer.
import assert from 'node:assert/strict';
import {openSync, readSync, closeSync} from 'node:fs';
import {join} from 'node:path';
import {logTotal} from './grammar.mjs';

export function lens(manifest,dir,pack) {
  const D=2304, cap=manifest.inference.output.finalLogitSoftcapping;
  const eps=manifest.inference.normalization.rmsNormEps;
  const ids = [...new Set([...pack.roles.map(r=>r[0]),91,200010])].sort((a,b)=>a-b);
  assert.equal(cap,30);
  assert.equal(manifest.inference.normalization.rmsNormWeightOffset,false);
  function readRow(name,i) {
    const t=manifest.tensors[name],buf=Buffer.alloc(D*2);
    assert(t.dtype==='BF16'&&t.shape.at(-1)===D);
    let lo=i*buf.length,pos=0;
    for (const s of t.spans??[{shardIndex:t.shard,...t}]) {
      if (lo>=s.size) {lo-=s.size;continue;}
      const n=Math.min(buf.length-pos,s.size-lo);
      const fd=openSync(join(dir,manifest.shards[s.shardIndex].filename),'r');
      try {assert.equal(readSync(fd,buf,pos,n,s.offset+lo),n);}
      finally {closeSync(fd);}
      lo=0;pos+=n;
      if(pos===buf.length) break;
    }
    assert.equal(pos,buf.length);
    const bits=new Uint32Array(D);
    for(let j=0;j<D;j++) bits[j]=buf.readUInt16LE(2*j)<<16;
    return new Float32Array(bits.buffer);
  }
  const norm=readRow('model.norm.weight',0);
  const head=ids.map(id=>readRow('lm_head.weight',id));
  function project(x) {
    let ss=0;
    for(let k=0;k<D;k++) ss+=x[k]*x[k];
    const scale=1/Math.sqrt(ss/D+eps);
    return head.map(w=>{
      let dot=0;
      for (let k=0;k<D;k++) dot+=x[k]*w[k]*norm[k];
      return cap*Math.tanh(scale*dot/cap);
    });
  }
  function measure(raw,legal,final) {
    const indices=legal.map(id=>ids.indexOf(id));
    assert(indices.every(j=>j>=0));
    const states=new Float32Array(raw.buffer,raw.byteOffset,raw.byteLength/4);
    assert.equal(states.length,6*D);
    const read=i=>project(states.subarray(i*D,(i+1)*D));
    const views=[1,2,3].map(k=>{const x=read(k);return indices.map(j=>x[j]);});
    const tops=views.map(r=>legal[r.indexOf(Math.max(...r))]);
    const check=read(5);
    const maxErr=Math.max(...check.map((x,i)=>Math.abs(x-final[ids[i]])));
    const p=views.map(v=>{const z=logTotal(v);return v.map(x=>Math.exp(x-z));});
    let js=0;
    for (let j=0;j<legal.length;j++) {
      const m=(p[0][j]+p[1][j]+p[2][j])/3;
      for (const r of p) js+=r[j]*Math.log(r[j]/m)/3;
    }
    assert(Number.isFinite(js)&&Number.isFinite(maxErr));
    return {js,tops,maxErr};
  }
  return {measure,bytes:(ids.length+1)*D*4};
}
