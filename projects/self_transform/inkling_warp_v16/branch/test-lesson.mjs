import {decode,encode,moves,sha} from './lesson.mjs';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const pack=JSON.parse(readFileSync(process.argv[2]));
assert.equal(sha(readFileSync(process.argv[2])),'909167cdca9ad3576d3df44f2e7c81ae32cfc113f0a4c1db5ff23626ec657e15');
const {cases,feedback,jobs,grammar,profile,headers}=pack;
const model='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
const files=[];
for(const [k,job] of Object.entries(jobs)){
  const id={model,profile,job,header:headers[k]};
  const rows=cases.flatMap((x,j)=>x.job===k&&j<feedback.length?[{message:x.message,label:feedback[j]}]:[]);
  assert.equal(rows.length,16);
  const {file,digest}=encode(id,rows);
  const back=decode(id,file,digest);
  assert.deepEqual(back,rows);
  assert.equal(encode(id,back).digest,digest);
  const plan=moves(id,back,grammar);
  const n=plan.reduce((acc,x)=>acc+x.ask.length+x.answer.length,0);
  files.push([k,file.length,n]);
  for(const field of ['profile','job','model'])assert.throws(()=>decode({...id,[field]:'a'.repeat(64)},file,digest));
  assert.throws(()=>decode(id,file.subarray(0,-1),digest));
  assert.throws(()=>decode(id,file,'1'.repeat(64)));
  const bad=Buffer.from(file);bad[150]^=1;
  assert.throws(()=>decode(id,bad,digest));
  assert.throws(()=>decode(id,bad,sha(bad)));
  assert.throws(()=>encode(id,[...rows,{message:rows[0].message,label:'2'}]));
  assert.throws(()=>encode(id,[...rows,{message:[200000,200004,200002,200010],label:'10'}]));
  assert.throws(()=>encode(id,[...Array(51)].map(()=>rows[0])));
  const insert=Buffer.from(file);
  insert.writeUIntLE(200002,104+3*(2+id.header.length+2+2),3);
  Buffer.from(sha(insert.subarray(0,-32)),'hex').copy(insert,insert.length-32);
  assert.throws(()=>decode(id,insert,sha(insert)));
}
assert.equal(files.length,20);
assert.equal(files.reduce((n,x)=>n+x[2],0),13289);
console.log({catalogBytes:files.reduce((n,x)=>n+x[1],0),jobs:files.length,
  smallest:Math.min(...files.map(x=>x[1])),largest:Math.max(...files.map(x=>x[1]))});
