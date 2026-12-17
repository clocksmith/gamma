// Same ordered, non-overlapping copy language as v15 call_language.py.
// State consists only of the output tokens. Backing up to a prefix restores it.
import assert from 'node:assert/strict';

export const END = 200010, BAR = 91, EQ = 28, LIMIT = 48;
const starts = (seq,part) => part.length <= seq.length && part.every((id,i)=>seq[i]===id);

export function language(pack,q) {
  const actions = pack.actions[q.desk];
  const names = pack.roles;
  const cost = Math.min(...names.map(s=>s.length)) + 1;
  const best = k => Math.min(...q.terms.filter(([i])=>i>=k).map(t=>t[2].length));
  function allowed(ids) {
    const legal = new Set(), left = LIMIT-ids.length;
    let part=[], phase=0, fields=0, cursor=0;
    for (const id of ids) {
      if (id === BAR) {
        if (phase === 2) {
          cursor = Math.min(...q.terms.filter(([i,,s])=>i>=cursor &&
            s.length===part.length && starts(s,part)).map(x=>x[1]));
          assert(Number.isFinite(cursor));
        } else assert.equal(phase,0);
        fields++;
        phase=1;
        part=[];
      } else if (id === EQ) {
        assert.equal(phase,1);
        phase=2;
        part=[];
      } else {
        assert.notEqual(id,END);
        part.push(id);
      }
    }
    function offer(seq,delim,after) {
      if (starts(seq,part) && seq.length-part.length+1+after<=left)
        legal.add(seq[part.length]??delim);
    }
    if (phase===0) {
      for (const a of actions) offer(a,BAR,cost+best(0)+1);
    } else if (phase===1) {
      for (const name of names) offer(name,EQ,best(cursor)+1);
    } else {
      for (const [i,j,s] of q.terms) if (i>=cursor) {
        offer(s,END,0);
        if (fields<4) offer(s,BAR,cost+best(j)+1);
      }
    }
    assert(legal.size>0);
    return [...legal].sort((a,b)=>a-b);
  }
  return allowed;
}

export function bestId(row,legal) {
  return legal.reduce((best,x)=>row[x]>row[best] ? x : best);
}

export function logTotal(row) {
  let mx=-Infinity;
  for (let i=0;i<row.length;i++) if (row[i]>mx) mx=row[i];
  let sum=0;
  for (let i=0;i<row.length;i++) sum+=Math.exp(row[i]-mx);
  assert(Number.isFinite(sum)&&sum>0);
  return mx+Math.log(sum);
}

export function uncertainty(row,legal) {
  const logits=legal.map(x=>row[x]);
  const z=logTotal(logits);
  const sorted=logits.toSorted((a,b)=>b-a);
  return {
    margin:sorted.length>1?sorted[0]-sorted[1]:null,
    mass:Math.exp(z-logTotal(row)),
    n:legal.length
  };
}
