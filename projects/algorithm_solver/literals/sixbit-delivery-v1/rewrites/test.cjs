const assert = require('node:assert/strict');
const {runInNewContext} = require('node:vm');
const {variants} = require('./variants.cjs');
(async()=>{
 for (const source of [
  'function f(first,second){return first.map(t=>t+second)}; f([1,2],7).join(",")',
  'function f(first){return {first}}; JSON.stringify(f(7))',
  'function f(first){const a=9;return (second=>first+second+a)(3)};f(2)',
  'function f(first=1){return first};f()',
  'function f(first){return eval("first")};f(3)',
  'function f(first){return "π"+first};f(4)']) {
   const r=await variants(source);
   for(const s of [r.canonical,r.minified,...r.choices]) assert.equal(runInNewContext(s),runInNewContext(source));
 }
 const plain='function f(first,second){return first+second}';
 assert.notEqual((await variants(plain)).canonical,plain);
 assert.equal((await variants('function f(first){return {first}}')).canonical,'function f(first){return {first}}');
 assert.equal((await variants('const x = <jsx/>')).status,'unsupported');
 console.log('rewrite controls passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
