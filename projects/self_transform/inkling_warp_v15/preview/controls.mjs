// Read public data and reproduce the training-only neighbors. No access to the answer file.
import {readFileSync} from 'node:fs';
import {retrieval} from './retrieve.mjs';
const pack=JSON.parse(readFileSync(process.argv[2]));
const examples=JSON.parse(readFileSync(new URL('./examples.json',import.meta.url)));
const rank=retrieval(pack.demos);
function entry(x){
  const neighbors=rank(x.text,5,x.group);
  const v=k=>[0,1,2,3].map(i=>Number(neighbors.slice(0,k).reduce(
    (s,n)=>s+Number(examples[n].labels[i]),0)>k/2)).join('');
  return {neighbors,one:v(1),three:v(3),five:v(5)};
}
console.log(JSON.stringify({support:pack.demos.map(entry),cases:pack.cases.map(entry)}));
