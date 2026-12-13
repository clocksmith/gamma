// Reuse v8's exact calibration, coordinate selection, packet and inverse.
import {sha,H,W,modes,walk} from './lift.mjs';
import {peft,factors,calibrate} from './fit.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const file=n=>fs.readFileSync(n);
const rows=n=>file(n).toString().trim().split('\n').filter(s=>s.startsWith('{')).map(JSON.parse);
const floats=n=>new Float32Array(Uint8Array.from(file(n)).buffer);
const log=rows('d1.jsonl'),pin=log[0].pin;
const meta=log.find(r=>r.type==='quantized');
const s=floats('scale.bin'),dir=floats('dir.bin');
const u=Float64Array.from(dir,(v,i)=>v/s[i]);
const high=Math.max(...u.map(Math.abs)),row=Int32Array.from(u,x=>Math.round(4096*x/high));
const q=Int16Array.from(floats('baseline.bin'),(v,i)=>Math.round(v/s[Math.floor(i/W)]));
assert.equal(q.length,H*W);
assert.equal(sha(q,s),meta.initial);
assert.equal(sha(row),meta.row);
const cases=JSON.parse(file('dev.json')).filter(x=>x.part==='fit');
const tapes=rows('dev.log');
const fit=cases.map(c=>{
  const h=tapes.find(z=>z.id===c.id);
  const t=floats('cache/'+h.file);
  assert.equal(sha(t),h.sha);
  return {y:c.gold==='YES'?1:-1,key:t.slice(6*W,7*W)};
});
const {d,cols}=factors(fit),out=[];
for(const arm of modes)for(const sign of [1,-1]){
  const {p,...info}=calibrate(q,s,pin,row,cols,arm,sign);
  const id=arm+sign;
  walk(q,p,pin,row);
  const installed=sha(q,s);
  // Temporary FP32 export for diagnostic CPU inference. Not a memory claim.
  fs.writeFileSync(id+'.weight',Float32Array.from(q,(v,i)=>v*s[Math.floor(i/W)]));
  walk(q,p,pin,row,true);
  const restored=sha(q,s);
  assert.equal(restored,meta.initial);
  out.push({arm,sign,packet:p.toString('base64'),installed,restored,...info});
}
const lora=peft(d,dir,.08*Math.sqrt(out[0].energy));
fs.writeFileSync('dense.bin',lora);
fs.writeFileSync('programs.json',JSON.stringify({adapter:sha(lora),initial:meta.initial,out},null,2)+'\n');
