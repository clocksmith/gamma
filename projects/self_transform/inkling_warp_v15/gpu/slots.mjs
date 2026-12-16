// Exact format-aware expert address changes. Router order and mixture are immutable.
import assert from 'node:assert/strict';

export const layers=[0,1,2,3,4,5,18,19,20,21,22,23];
const all=Array.from({length:128},(_,i)=>i);
const sym=all.filter(i=>i>0 && Math.floor(Math.log2(i))%2===0);
const split=[all.filter(i=>i<32||i>=64),all.slice(64)];
export const pool={even:[sym,sym],wide:split};
export const names=['lru','freq','density','decay','clock','soon'];
const decay=2**(-.25);
function key(format,row){return format*128+row;}
function conflicts(format,row){
  const other=1-format;
  const ans=[key(other,row>>1)];
  if(row<64) ans.push(key(other,row*2),key(other,row*2+1));
  return [...new Set(ans)];
}
const near=Array.from({length:256},(_,q)=>conflicts(q>>7,q&127));

// The two types use W and S units in ratios 1:2 and 2:1 respectively.
// e is incompatible precisely with its parent and its children in the
// other type's binary tree. There is a cross-edge at zero.
export function layoutTest(){
  for(const [id,parts] of Object.entries(pool)){
    const pairs=parts.flatMap((rows,f)=>rows.map(e=>key(f,e)));
    for(let j=0;j<2;j++){
      const occupied=new Set();
      for(const q of pairs){
        const n=(q>>7)===j?1:2;
        for(let k=0;k<n;k++) occupied.add((q&127)*n+k);
      }
      assert.equal(occupied.size,parts[0].length*(1+j)+parts[1].length*(2-j));
      assert(Math.max(...occupied)<256);
    }
    assert.deepEqual(parts.map(x=>x.length),id==='even'?[85,85]:[96,64]);
  }
  for(const a of all)for(const b of all){
    const clash=(a===2*b||a===2*b+1||b===2*a||b===2*a+1);
    assert.equal(near[a].includes(128+b),clash);
    assert.equal(near[128+b].includes(a),clash);
  }
}

export function slots(layout,policy){
  const choices=pool[layout];
  assert(choices && names.includes(policy));
  const outside=choices.map(rows=>all.filter(x=>!rows.includes(x)));
  const owners=new Int16Array(256), address=new Int16Array(1536);
  const touched=new Int32Array(1536), frequency=new Uint32Array(1536), heat=new Float64Array(1536);
  let step=0;
  function reset(){
    owners.fill(-1);address.fill(-1);touched.fill(-1);frequency.fill(0);heat.fill(0);
    step=0;
  }
  reset();
  function forget(q){
    const who=owners[q];
    if(who!==-1) address[who]=-1;
    owners[q]=-1;
  }
  function rank(who){
    if(who<0)return -1;
    const age=step-touched[who];
    // At a multiple of 12 either pinned or already passed at this call.
    const wait=12-age%12;
    const value=heat[who]*decay**Math.floor(age/12);
    if(policy==='clock')return value/wait;
    if(policy==='soon')return 1/wait;
    if(policy==='decay')return value;
    if(policy==='density')return frequency[who]/age;
    if(policy==='freq')return frequency[who];
    return touched[who];
  }
  function map(layer,ids){
    const l=step%12;
    assert.equal(layer,layers[l]);
    const f=Number(layer>=20), base=128*l;
    const needed=[...new Set(ids)];
    const moves=[];
    for(const e of needed){
      assert(Number.isInteger(e)&&e>=0&&e<128);
      const x=base+e, last=touched[x];
      heat[x]=last<0?1:1+heat[x]*decay**((step-last)/12);
      touched[x]=step;
      frequency[x]++;
    }
    const misses=needed.filter(e=>address[base+e]===-1);
    const candidates=[];
    for(const r of choices[f]){
      const q=key(f,r), w=owners[q];
      if(w>=0&&touched[w]===step)continue;
      candidates.push({q,value:rank(w),at:w<0?-1:touched[w]});
    }
    candidates.sort((a,b)=>a.value-b.value||a.at-b.at||a.q-b.q);
    // A large chunk may need every row of one format. The other bank
    // can rebuild later. No eviction may invalidate the current call.
    if(candidates.length<misses.length){
      for(const r of outside[f]){
        const q=key(f,r), w=owners[q];
        if(w<0||touched[w]!==step)candidates.push({q});
      }
    }
    assert(candidates.length>=misses.length);
    for(let j=0;j<misses.length;j++){
      const e=misses[j], x=base+e, q=candidates[j].q;
      forget(q);
      near[q].forEach(forget);
      address[x]=q;owners[q]=x;
      moves.push([e,q&127]);
    }
    const remap=Uint32Array.from(ids,e=>address[base+e]&127);
    for(const e of needed){
      const q=address[base+e];
      assert(q>=0 && (q>>7)===f && owners[q]===base+e);
    }
    step++;
    return {moves,remap};
  }
  return {map,reset,bytes:[owners,address,touched,frequency,heat].reduce((s,b)=>s+b.byteLength,0)};
}
