// No model or GPU. Exercise forced and free continuation and the exact subset reducer.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {readFileSync} from 'node:fs';
import {BAR,EQ,END,language,logTotal,uncertainty} from './grammar.mjs';
const dir=resolve(process.argv[2]);
const {finish,valid,span}=await import(pathToFileURL(join(dir,'worker/doppler/panel.mjs')));
const pack=JSON.parse(readFileSync(join(dir,'inputs.json')));
let total=0;
for (const q of pack.items) {
  const allowed=language(pack,q);
  const first=pack.actions[q.desk][0].concat(BAR);
  const root={ids:first,legal:allowed};
  const legal=allowed(first);
  assert.equal(legal.length,new Set(pack.roles.map(x=>x[0])).size);
  assert(!legal.includes(END));
  for (let r=0;r<38;r++) {
    const path=span(pack,r,false);
    assert(valid(allowed,first,path));
    assert(!valid(allowed,first,[...path,END]));
    total++;
  }
}
const toy={actions:{a:[[41],[41,42]]},roles:[[13],[13,14],[15]]};
const q={desk:'a',terms:[[0,1,[7]],[0,2,[7,8]],[1,2,[8]]]};
const allowed=language(toy,q);
assert.deepEqual(allowed([41]),[42,BAR]);
assert.deepEqual(allowed([41,BAR,13]),[14,EQ]);
assert.deepEqual(allowed([41,BAR,13,EQ,7]),[8,BAR,END]);
assert.deepEqual(allowed([41,BAR,13,EQ,7,8]),[END]);
const row=new Float32Array(END+1).fill(-100);
row[13]=8; row[15]=5; row[14]=1; row[7]=4; row[8]=1; row[EQ]=7; row[END]=2;
const u=uncertainty(row,allowed([41,BAR]));
assert.equal(u.n,2);assert.equal(u.margin,3);
assert(Math.abs(u.mass-(Math.exp(8)+Math.exp(5))/Math.exp(logTotal(row)))<1e-12);
assert.equal(uncertainty(row,[END]).margin,null);
const io={pack:toy,next:async()=>row};
const first={row,ids:[41,BAR],legal:allowed};
const before=JSON.stringify(first.ids);
const auto=await finish(io,first);
assert.deepEqual(auto.ids,[41,BAR,13,EQ,7,END]);
const same=await finish(io,first,0);
assert.equal(same.steps,auto.steps);
assert.deepEqual(same.ids,auto.ids);
const manual=await finish(io,first,1);
assert.deepEqual(manual.ids,[41,BAR,13,14,EQ,7,END]);
assert(Math.abs(manual.logp-(8+1+7-3*logTotal(row)))<1e-10);
const extra={row,ids:auto.ids.slice(0,-1),legal:allowed,optional:true};
assert.deepEqual((await finish(io,extra,toy.roles.length)).ids,auto.ids);
assert.deepEqual((await finish(io,extra,2)).ids,extra.ids.concat(BAR,15,EQ,8,END));
assert.equal(JSON.stringify(first.ids),before);
const signal=AbortSignal.abort();
await assert.rejects(finish(io,first,0,signal),{name:'AbortError'});
console.log('ok',total,'admissible first spans, shared paths, continuation and STOP');
