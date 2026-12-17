// Test the exact raw-text route against the open inputs previously tokenized with the pinned model.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';

const [code,model,queue]=process.argv.slice(2);
const load=p=>import(pathToFileURL(resolve(code,p)));
const {Tokenizer}=await load('src/inference/tokenizer.js');
const {parseManifest}=await load('src/formats/rdrr/parsing.js');
const sha=b=>createHash('sha256').update(b).digest('hex');
const manifest=readFileSync(resolve(model,'manifest.json'));
const names=readFileSync(resolve(model,'tokenizer.json'));
const original=readFileSync(queue);
assert.equal(sha(manifest),'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17');
assert.equal(sha(names),'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04');
assert.equal(sha(original),'909167cdca9ad3576d3df44f2e7c81ae32cfc113f0a4c1db5ff23626ec657e15');
const data=JSON.parse(original);
const tokenizer=new Tokenizer();
await tokenizer.initialize(parseManifest(manifest.toString()),{loadTokenizerJson:async()=>names.toString()});
const jobs=new Set(),wanted=[],actual=[],diff=[];
function pair(k,text,start,expect){
  const got=[start,200004,...tokenizer.encode(text),200010];
  if(got.length!==expect.length||got.some((v,i)=>v!==expect[i]))diff.push(k);
  actual.push(got);wanted.push(expect);
}
for(const [i,{text,job,message}]of data.cases.entries()){
  const [head,body]=text.split('\nItem: ');
  if(!jobs.has(job)){
    jobs.add(job);
    pair(job,head,200002,data.headers[job]);
  }
  pair(i,'Item: '+body,200000,message);
}
assert.equal(jobs.size,20);
assert.equal(actual.length,500);
console.log('Headers and item encodings',actual.length,'mismatches',diff.length,diff);
console.log('expected',sha(JSON.stringify(wanted)),'got',sha(JSON.stringify(actual)));
assert.deepEqual(diff,[]);
