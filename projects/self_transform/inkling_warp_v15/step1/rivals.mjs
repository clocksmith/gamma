// Lexical top-four retrieval. Never consult answers, desk identity, or history.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

export const sha = data=>createHash('sha256').update(data).digest('hex');
export const key = x=>sha(JSON.stringify(x));
export const hashOrder = (n,salt)=>Array.from({length:n},(_,i)=>i).sort((a,b)=>
  key([salt,a])<key([salt,b])?-1:1);

function terms(input) {
  const content=input.replace(/^Plan (?:[A-Z]+-?\d+|this change)\. /,'');
  const sentences=content.toLowerCase().split('.').map(x=>x.trim()).filter(Boolean);
  // Both phrases and their words. For missing refs use a feature in place of the identifier.
  return new Set([...sentences,...sentences.flatMap(s=>s.split(' ')),
    ...(input.startsWith('Plan this change.')?['missing reference']:[])]);
}

export function retrieve(demo,text) {
  const ds=demo.map(x=>terms(x.text)),q=terms(text),n=ds.length;
  const weight=t=>Math.log((n+1)/(1+ds.filter(d=>d.has(t)).length))+1;
  const norm=u=>Math.hypot(...[...u].map(weight));
  const score=ds.map((d,id)=>({id,cos:[...q].reduce((s,t)=>s+(d.has(t)?weight(t)**2:0),0)/norm(q)/norm(d)}));
  return score.sort((a,b)=>b.cos-a.cos||a.id-b.id).slice(0,4).map(x=>x.id);
}

export function supplement(arm,profile,text) {
  const selected=arm==='full'?[0,1,2,3]:retrieve(profile.demo,text);
  const ids=arm==='full'?[]:[...profile.start,...selected.flatMap(i=>profile.demo[i].ids),...profile.finish];
  const n=profile[arm].length+ids.length;
  assert(arm==='full'?n>1500&&n<=2200:n<=400);
  return {ids,selected,n};
}
