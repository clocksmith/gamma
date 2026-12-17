// Retain boundary corrections, plus a first example of each answer combination.
// A later confirmation can be useful as an observation without becoming a prompt token.
import assert from 'node:assert/strict';

export function lessons(){
  const seen=new Map();
  let next=0;
  return function observe(index,job,prediction,confirmed){
    assert.equal(index,next);
    assert(typeof job==='string'&&/^j[0-9]{2}$/.test(job));
    for(const value of [prediction,confirmed])assert(typeof value==='string'&&/^[01]{2}$/.test(value));
    const current=seen.get(job)??0;
    const bit=1<<Number.parseInt(confirmed,2);
    const novel=(current&bit)===0;
    const error=prediction!==confirmed;
    seen.set(job,current|bit);
    next++;
    return {novel,error,keep:novel||error};
  };
}
