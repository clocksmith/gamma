// Recover three original vectors for local verification. Never distribute the raw rows.
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import assert from 'node:assert/strict';
const [folder,dest]=process.argv.slice(2);
const raw=readFileSync(join(folder,'manifest.json'));
const hash=b=>createHash('sha256').update(b).digest('hex');
assert.equal(hash(raw),'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17');
const p=JSON.parse(raw);
assert.equal(p.hashAlgorithm,'blake3');
assert.equal(p.inference.output.tieWordEmbeddings,false);
assert.equal(p.inference.normalization.rmsNormEps,1e-6);
assert.equal(p.inference.output.finalLogitSoftcapping,30);
const norm=p.tensors['model.norm.weight'],head=p.tensors['lm_head.weight'];
assert.deepEqual(head.shape,[200058,2304]);
assert.equal(head.dtype,'BF16');
assert.equal(norm.dtype,'BF16');
assert.equal(norm.size,4608);
const blake=createRequire(import.meta.url)('blake3-wasm');
function take(k,offset){
  const s=p.shards[k],buf=readFileSync(join(folder,s.filename));
  assert.equal(blake.hash(buf).toString('hex'),s.hash);
  const piece=buf.subarray(offset,offset+4608);
  assert.equal(piece.length,4608);
  return piece;
}
function getRow(r){
  let a=r*4608;
  for(const s of head.spans){
    if(a<s.size){
      assert(a+4608<=s.size);
      return take(s.shardIndex,s.offset+a);
    }
    a-=s.size;
  }
  throw Error('Missing row');
}
const bytes=Buffer.concat([take(norm.shard,norm.offset),getRow(150166),getRow(155156)]);
assert.equal(hash(bytes),'38afa231a4b28ac07e0942c6c9b51da12ad6178cad83a9226ec7b7f720cdf593');
writeFileSync(dest,bytes,{flag:'wx',mode:0o600});
console.log(bytes.length,hash(bytes));
