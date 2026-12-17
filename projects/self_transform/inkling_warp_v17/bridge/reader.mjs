// Portable inference for the frozen 6-observation change reader. No model or cache writes.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';

const dim=2304,levels=6,width=dim*levels;
const model='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
const hex=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
export const id=raw=>createHash('sha256').update(raw).digest('hex');
export const permitted=['00','10','01','11'];

function validate(x){
  assert(Number.isFinite(x));
  return x;
}

export function changes(raw){
  assert(Buffer.isBuffer(raw)&&raw.length===width*4);
  const terms=new Float64Array(width);
  for(let l=0;l<levels;l++){
    let length=0;
    for(let j=l*dim;j<(l+1)*dim;j++){
      const x=raw.readFloatLE(j*4);
      terms[j]=x;length+=x*x;
    }
    const s=Math.max(1e-12,Math.sqrt(validate(length)));
    for(let j=l*dim;j<(l+1)*dim;j++)terms[j]/=s;
  }
  for(let j=width-1;j>=dim;j--)terms[j]-=terms[j-dim];
  return terms;
}

function at(address,job,p,definition){
  assert.equal(address.checkpoint,model);
  assert.equal(address.job,job);
  assert.equal(address.role,p);
  assert(hex(definition)&&address.question===definition);
  assert(hex(address.root)&&hex(address.sha));
  return address.sha;
}

export function apply(raw,permit,job,p,definition,x,scores){
  const check=at(permit,job,p,definition);
  assert(Buffer.isBuffer(raw)&&raw.length<16385&&raw.length>width+68);
  assert.equal(id(raw),check);
  assert.equal(id(raw.subarray(0,-32)),raw.subarray(-32).toString('hex'));
  const head=raw.readUInt32LE(0)+4;
  assert(head<512&&head+width+32+32===raw.length);
  const info=JSON.parse(raw.subarray(4,head).toString());
  assert.deepEqual(info,{address:{version:'projects1',role:p,job,kind:'change8',mode:'plain',root:permit.root},
    parts:[['values','|i1',[6,2304]],['step','<f4',[6]],['ab','<f4',[2]]]});
  assert.equal(x.length,width);
  assert(p==='A'||p==='B');
  assert.equal(scores.length,4);
  const idx=p==='A'?0:1;
  const gap=v=>Math.max(...scores.filter((s,i)=>permitted[i][idx]===v).map(validate));
  const prior=Math.tanh((gap('1')-gap('0'))/3);
  let correction=0;
  for(let l=0;l<levels;l++){
    const scale=raw.readFloatLE(head+width+4*l);
    assert(scale>0&&Number.isFinite(scale));
    let s=0;
    for(let j=l*dim;j<(l+1)*dim;j++)s+=raw.readInt8(head+j)*scale*x[j];
    correction+=s;
  }
  const a=raw.readFloatLE(head+width+24),b=raw.readFloatLE(head+width+28);
  const value=validate(a+b*prior+correction);
  const bytes=Buffer.alloc(8);
  bytes.writeDoubleLE(value);
  return {decision:value>=0?'1':'0',bits:bytes.toString('hex'),file:check};
}

export function receiver(folder,registry,definitions,read=readFileSync){
  // Removing a role revokes access. Restoring one requires a fresh caller-provided approval.
  const active=new Map();
  function add(job,p,approval){
    assert(/^(sample[12]|p0[1-9]|p1[0-9]|p20)$/.test(job)&&['A','B'].includes(p));
    assert(!active.has(job+p));
    at(approval,job,p,definitions[job]);
    active.set(job+p,Object.freeze({...approval}));
  }
  assert.deepEqual(Object.keys(registry).sort(),Object.keys(definitions).sort());
  for(const [job,pair] of Object.entries(registry)){
    assert.deepEqual(Object.keys(pair).sort(),['A','B']);
    for(const p of ['A','B'])add(job,p,pair[p]);
  }
  return {
    remove(job,p){assert(active.delete(job+p));},
    add,
    reply(job,raw,scores,roles){
      assert.deepEqual(roles,[...new Set(roles)]);
      assert(roles.length>=1&&roles.length<=2&&roles.every(p=>p==='A'||p==='B'));
      const x=changes(raw);
      const result={};
      for(const p of roles){
        const entry=active.get(job+p);
        assert(entry,'missing authorization');
        const bytes=read(join(folder,job+'-'+p+'.skill'));
        result[p]=apply(bytes,entry,job,p,definitions[job],x,scores);
      }
      return result;
    }
  };
}
