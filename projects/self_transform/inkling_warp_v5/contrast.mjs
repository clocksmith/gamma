// Fit one discriminating direction per site. The decoder stays LP04.
import assert from 'node:assert/strict';
import {compile,unpack} from './decision-codec.mjs';

const dot=(x,y)=>x.reduce((s,v,i)=>s+v*y[i],0);
const sum=xs=>Float64Array.from(xs[0],(_,i)=>xs.reduce((s,v)=>s+v[i],0));
const norm=x=>Math.sqrt(dot(x,x));
function unit(x){const n=norm(x);assert(n>0);return x.map(v=>v/n)}

export function residual(keys,fit){
  assert(keys.length===4&&keys.every(k=>k.length===3072));
  const center=unit(sum(keys));
  const diffs=[0,2].map(i=>{
    assert(fit[i].pair===fit[i+1].pair&&fit[i].label!==fit[i+1].label);
    const s=fit[i].label==='NO'?1:-1;
    return unit(Float64Array.from(keys[i],(v,j)=>s*(v-keys[i+1][j])));
  });
  const d=sum(diffs),bias=dot(d,center);
  const target=unit(d.map((v,i)=>v-center[i]*bias));
  // Spend 56 pairs. Pair the strongest remaining coefficient with an
  // opposite contribution to the mean. Approximate cancellation using
  // the codec's actual 1..8 magnitude grid, before final normalization.
  const order=Array.from(target.keys()).sort((i,j)=>Math.abs(target[j])-Math.abs(target[i])||i-j);
  const weights=new Float64Array(3072),step=Math.abs(target[order[0]])/8;
  const q=i=>Math.sign(target[i])*Math.max(1,Math.round(Math.abs(target[i])/step));
  let leak=0;
  for(let k=0;k<56;k++){
    const i=order.find(j=>!weights[j]&&target[j]!==0);
    assert(i!==undefined);
    weights[i]=q(i);
    leak+=weights[i]*center[i];
    let best=-Infinity,index=-1;
    for(const j of order){
      if(weights[j]||!target[j]) continue;
      const v=q(j),next=leak+v*center[j];
      if(v*center[j]*leak>0) continue;
      const score=target[j]*v-2*Math.abs(next);
      if(score>best){best=score;index=j}
    }
    assert(index>=0,'No balancing coordinate.');
    weights[index]=q(index);
    leak+=weights[index]*center[index];
  }
  return {weights,center,target};
}
export function encode(sites,fit,pin,labels){
  const r=sites.map(xs=>residual(xs,fit));
  const {packet}=compile(r.map(o=>[o.weights]),pin,1,labels.NO,labels.YES);
  const {keys}=unpack(packet,pin);
  return {packet,diagnostics:keys.map((key,l)=>({
    cosine:dot(key,r[l].target),meanProjection:dot(key,r[l].center),
    fitProjections:sites[l].map(v=>dot(key,v))
  }))};
}
