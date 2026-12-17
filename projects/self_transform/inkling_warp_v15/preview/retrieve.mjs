// Ranking sees text only. Hold out siblings when checking example fit.
import assert from 'node:assert/strict';

function terms(s){
  const w=s.toLowerCase().match(/[\p{L}\p{N}]+/gu)??[];
  return new Set([...w,...w.slice(1).map((v,i)=>w[i]+' '+v)]);
}

export function retrieval(rows){
  const df=new Map();
  const titles=rows.map(x=>terms(x.text));
  for(const doc of titles)for(const w of doc)df.set(w,(df.get(w)??0)+1);
  const weight=w=>Math.log((rows.length+1)/((df.get(w)??0)+1))**2;
  const norm=u=>Math.sqrt([...u].reduce((x,w)=>x+weight(w),0));
  const norms=titles.map(norm);
  return (text,k=4,except=null)=>{
    const q=terms(text),d=norm(q);
    const scores=titles.map((t,i)=>{
      let v=0;
      for(const w of q)if(t.has(w))v+=weight(w);
      return {i,val:v/(d*norms[i])};
    });
    const seen=new Set([except]),out=[];
    for(const {i} of scores.sort((a,b)=>b.val-a.val||a.i-b.i)){
      if(seen.has(rows[i].group))continue;
      seen.add(rows[i].group);
      out.push(i);
      if(out.length===k)return out;
    }
    assert.fail('too few distinct examples');
  };
}
