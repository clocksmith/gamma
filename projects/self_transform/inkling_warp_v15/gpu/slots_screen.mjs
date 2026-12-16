// Replay logical selections against the physical byte ranges of the four buffers.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {slots,layoutTest,layers,names,pool} from './slots.mjs';
const digest=b=>createHash('sha256').update(b).digest('hex');
const units=[2654208,165888,1327104,82944];
const variants=Object.keys(pool).flatMap(tag=>names.map(p=>tag+'-'+p));

function load(dir,e){
  const h=e.choicesFile;
  assert(/^[0-9a-f]{64}$/.test(h)&&['fresh','timed','shots'].includes(e.arm));
  const bytes=readFileSync(resolve(dir,e.arm+'-'+h+'.choices'));
  assert.equal(h,digest(bytes));
  const items=[], check=createHash('sha256');
  let offset=0;
  for(let j=0;j<e.page.outer;j++){
    const n=bytes.readUInt16LE(offset);offset+=2;
    assert(n>0&&n%8===0);
    const ids=bytes.subarray(offset,offset+n);offset+=n;
    assert.equal(ids.length,n);
    const words=Buffer.alloc(4*n);
    ids.forEach((id,i)=>words.writeUInt32LE(id,i*4));
    check.update(words);
    items.push(ids);
  }
  assert.equal(offset,bytes.length);
  assert.equal(check.digest('hex'),e.page.orders);
  return items;
}

function trial(calls,layout,policy){
  const binder=slots(layout,policy);
  const fields=units.map(()=>new Int32Array(256).fill(-1));
  let original=0,uploaded=0,extra=0;
  for(const [k,ids] of calls.entries()){
    const i=layers[k%12];
    const {moves,remap}=binder.map(i,ids);
    extra+=remap.byteLength;
    const distinct=new Set(ids).size;
    for(const [j,unit] of units.entries()){
      const n=Number(i>=20)===(j&1)?1:2;
      original+=unit*n*distinct;
      uploaded+=unit*n*moves.length;
      const buffer=fields[j];
      for(const [e,r] of moves)buffer.fill(128*i+e,n*r,n*(r+1));
      for(let h=0;h<ids.length;h++){
        const v=128*i+ids[h],a=n*remap[h];
        assert.equal(buffer[a],v);
        assert.equal(buffer[a+n-1],v);
      }
    }
  }
  return {original,uploaded,extra,bytes:binder.bytes};
}

layoutTest();
const [dir]=process.argv.slice(2);
if(!dir){
  let s=729;
  function rand(){s=(Math.imul(s,1664525)+1013904223)>>>0;return s/2**32;}
  const calls=[];
  for(let i=0;i<1200;i++){
    const n=i<12?128:i%36<12?Math.floor(1+rand()*128):8;
    const x=Array.from({length:128},(_,j)=>j);
    for(let j=0;j<n;j++){
      const m=j+Math.floor(rand()*(128-j));
      [x[m],x[j]]=[x[j],x[m]];
    }
    calls.push(Uint8Array.from([...x.slice(0,n),x[0]]));
  }
  for(const name of variants)trial(calls,...name.split('-'));
  console.log(variants.length*calls.length,'mixed calls and 16384 edge pairs passed');
}else{
  const rows=readFileSync(resolve(dir,'events.jsonl'),'utf8').trim().split('\n').map(JSON.parse);
  assert.equal(rows.at(-1).event,'complete');
  const results=[];
  for(const q of rows.filter(x=>x.kind==='code')){
    const c=load(dir,q);
    const item={arm:q.arm,order:q.page.orders};
    for(const method of variants){
      const v=trial(c,...method.split('-'));
      assert.equal(v.original,q.page.coldBytes);
      assert.equal(v.extra,q.page.readback);
      item[method]=v.uploaded;
      item.extra=v.extra;
      item.meta=v.bytes;
    }
    results.push(item);
  }
  assert.equal(results.length,48);
  console.log(JSON.stringify(results,null,1));
}
