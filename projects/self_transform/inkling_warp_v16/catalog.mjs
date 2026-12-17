// Only a complete trusted profile may be activated. A digest confirms identity, not authorship.
import assert from 'node:assert/strict';
import {start,observe,archive,hex,count} from './memory.mjs';
const now=()=>performance.now();
const maxBytes={small:16384,medium:65536,large:262144,calibrate:16384,output:262144};

// Each job is replaceable. A pending answer owns its feedback, and can be canceled.
export function catalog(model,role,kind){
  const ledger=new Map();
  let pending=null;
  const identities=job=>[0,1].map(field=>({model,role,kind,job,field}));
  function create(job){
    return identities(job).map(id=>archive(start(id)));
  }
  function check(job,pair){
    assert.equal(pair.length,2);
    const ns=identities(job).map((id,i)=>count(pair[i],id));
    assert.equal(ns[0],ns[1]);
    assert(pair[0].data.length+pair[1].data.length<=maxBytes[kind]);
    return ns[0];
  }
  function ask(job,gaps,blocks){
    const t=now();
    assert(!pending);
    assert.equal(gaps.length,2);assert.equal(blocks.length,2);
    const pair=ledger.get(job)??create(job);
    const steps=check(job,pair),bound=now();
    const reads=identities(job).map((id,i)=>observe(id,pair[i],gaps[i],blocks[i]));
    const forward=now();
    const base=gaps.map(a=>a>0?'1':'0').join('');
    const scores=reads.map(r=>r.score);
    const prediction=reads.map(r=>r.vote).join('');
    const bytes=pair[0].data.length+pair[1].data.length;
    const checksums=pair.map(a=>a.approved);
    const ticket=Object.freeze({prediction,base,scores,steps,bytes,checksums});
    pending=ticket;
    const charged=now();
    function commit(label){
      assert(ticket===pending);
      const a=now();
      if(label!==null){
        assert(typeof label==='string'&&/^[01]{2}$/.test(label)&&steps<16);
        const next=reads.map((r,i)=>archive(r.correct(label[i])));
        assert.equal(check(job,next),steps+1);
        // Install the pair together only after validating both children.
        ledger.set(job,next);
      }
      pending=null;
      const result=ledger.get(job)??pair;
      const after=result.map(x=>x.approved),size=result.reduce((s,v)=>s+v.data.length,0);
      return {after,size,update:now()-a};
    }
    function alone(field){
      assert(pending===ticket && (field===0||field===1));
      // Re-attach a single file using its approved digest without even reading its sibling.
      const {data,approved}=pair[field];
      const fresh=observe(identities(job)[field],{data:Buffer.from(data),approved},gaps[field],blocks[field]);
      assert(Object.is(fresh.score,scores[field])&&fresh.vote===prediction[field]);
      return fresh.score;
    }
    return {result:ticket,commit,alone,bind:bound-t,inference:forward-bound,ms:charged-t};
  }
  return {
    ask,
    freeze(job){
      assert(!pending&&ledger.has(job));
      return ledger.get(job).map(({data,approved})=>({data:Buffer.from(data),approved}));
    },
    restore(job,saved){
      assert(!pending);
      check(job,saved);
      ledger.set(job,saved.map(({data,approved})=>({data:Buffer.from(data),approved})));
    },
    forget(job){
      assert(!pending); return ledger.delete(job);
    },
    bytes(){
      return Array.from(ledger.values()).reduce((t,pair)=>t+pair[0].data.length+pair[1].data.length,0);
    },
    state(){
      return hex(JSON.stringify([...ledger].map(([job,pair])=>[job,...pair.map(x=>x.approved)]).sort()));
    }
  };
}
