import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const [dir, modulePath] = process.argv.slice(2);
const {hash}=await import(modulePath);
const raw=readFileSync(dir+'/manifest.json');
const sha=createHash('sha256').update(raw).digest('hex');
assert.equal(sha,'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17');
const m=JSON.parse(raw);
let size=0;
for (const s of m.shards) {
  const b=readFileSync(dir+'/'+s.filename);
  assert.equal(b.length,s.size);
  assert.equal(Buffer.from(await hash(b)).toString('hex'),s.hash);
  size+=s.size;
  if(s.index%25===0) console.error(s.index+1,size);
}
console.log(JSON.stringify({sha,shards:m.shards.length,size,blake3:true,verifier:createHash('sha256').update(readFileSync(modulePath)).digest('hex')}));
