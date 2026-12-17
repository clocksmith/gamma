// A separate runtime for the frozen output packages. No model execution.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

const hash=b=>createHash('sha256').update(b).digest('hex');
const shape=2304,block=64,norm=shape*2,header=204;
const scratch=new DataView(new ArrayBuffer(4));
function changed(w,step){
  scratch.setUint32(0,w<<16,true);
  const old=scratch.getFloat32(0,true);
  assert(Number.isFinite(old));
  if(!step)return w;
  scratch.setFloat32(0,old+step,true);
  const u=scratch.getUint32(0,true);
  const bits=(u+32767+((u>>>16)&1))>>>16;
  assert.notEqual(bits&0x7f80,0x7f80);
  return bits;
}
function read(q,i,bits){
  const j=shape/block+(bits===4?(i>>1):i);
  if(bits===8){
    const k=q.readInt8(j);
    assert.notEqual(k,-128);
    return k;
  }
  const code=(q[j]>>((i&1)*4))&15;
  assert.notEqual(code,8);
  return code>=8?code-16:code;
}
function step(row,q,mode,bits,sign){
  const output=Buffer.alloc(mode===3?norm*2:norm);
  assert.equal(row.length,norm);
  for(let i=0;i<shape;i++){
    const w=row.readUInt16LE(i*2);
    if(mode===2){
      output.writeUInt16LE(w^q.readUInt16LE(i*2),i*2);
      continue;
    }
    const e=q.readInt8(i>>6);
    assert(e>=-60&&e<=10);
    const d=sign*read(q,i,bits)*2**e;
    if(mode===1)output.writeUInt16LE(changed(w,d),i*2);
    else{
      scratch.setUint32(0,w<<16,true);
      const v=scratch.getFloat32(0,true)+d;
      assert(Number.isFinite(v));
      output.writeFloatLE(v,i*4);
    }
  }
  return output;
}

// The caller pins the model, role, job and entire artifact. Only the preflight can issue an edit.
export function load(row,bytes,expected){
  assert.equal(row.length,norm);
  assert(bytes.length<=16384&&bytes.length>header+32);
  assert.equal(hash(bytes),expected.file);
  assert.equal(hash(bytes.subarray(0,-32)),bytes.toString('hex',bytes.length-32));
  assert.equal(bytes.toString('latin1',0,4),'STR1');
  const mode=bytes[4],bits=bytes[5];
  assert([1,2,3].includes(mode));
  assert(mode===2?bits===16:bits===4||bits===8);
  assert.equal(bytes.readUInt16LE(6),shape);
  assert.equal(bytes.readUInt32LE(8),155156);
  const fields=Array.from({length:6},(_,k)=>bytes.toString('hex',12+k*32,44+k*32));
  assert.deepEqual(fields.slice(0,4),[expected.model,expected.job,expected.profile,hash(row)]);
  const length=mode===2?norm:shape/block+shape*bits/8;
  assert.equal(bytes.length,header+2*length+32);
  const code=[0,1].map(i=>Buffer.from(bytes.subarray(header+i*length,header+(i+1)*length)));
  function transition(src,i,reverse=false,commit=false){
    assert.equal(src.length,norm);
    assert(i===0||i===1);
    assert(mode!==3||(!reverse&&!commit));
    const [a,b]=reverse?[fields[4+i],fields[3]]:[fields[3],fields[4+i]];
    assert.equal(hash(src),a);
    const out=step(src,code[i],mode,bits,reverse?-1:1);
    assert.equal(hash(out),b);
    if(mode!==3){
      const back=step(out,code[i],mode,bits,reverse?1:-1);
      assert.equal(hash(back),a);
    }
    if(commit)out.copy(src);
    return out;
  }
  for(let i=0;i<2;i++)transition(row,i);
  return Object.freeze({mode,bits,transition});
}

function main(dir,src,asset,pin){
  const root=readFileSync(asset);
  assert.equal(hash(root),'38afa231a4b28ac07e0942c6c9b51da12ad6178cad83a9226ec7b7f720cdf593');
  const work=Buffer.from(root.subarray(-norm));
  const baseline=hash(work);
  const book=readFileSync(join(dir,'ledger.json'));
  assert.equal(hash(book),pin);
  const registry=JSON.parse(book),input=readFileSync(src);
  assert.equal(hash(input),registry.source);
  const pack=JSON.parse(input);
  let changes=0,external=0,trials=0;
  for(const [job,ledger] of Object.entries(registry.jobs)){
    for(const [name,attr] of Object.entries(ledger.files)){
      const raw=readFileSync(join(dir,job+'-'+name+'.bin'));
      const expected={model:'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17',
         profile:pack.profile,job:pack.jobs[job],file:attr.hash};
      const {mode,transition}=load(work,raw,expected);
      assert.throws(()=>load(work,raw,{...expected,job:expected.profile}));
      const bad=Buffer.from(raw);bad[header+1]^=32;
      assert.throws(()=>load(work,bad,expected));
      for(const i of [1,0,0,1]){
        if(mode!==3){
          transition(work,i,false,true);
          transition(work,i,true,true);
          changes++;
        }else{
          transition(work,i);
          external++;
        }
        assert.equal(hash(work),baseline);
      }
      trials++;
    }
  }
  console.log(JSON.stringify({trials,changes,external,baseline,restored:hash(work)}));
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)main(...process.argv.slice(2));
