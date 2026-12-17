// Recover only the device-independent last block mixer and convolution coefficients.
// The recovered bytes are local model data. Distribute the hash, never these bytes.
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {createRequire} from 'node:module';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const [folder,file]=process.argv.slice(2);
const manifest=readFileSync(join(folder,'manifest.json'));
const sum=b=>createHash('sha256').update(b).digest('hex');
const blake=createRequire(import.meta.url)('blake3-wasm');
assert.equal(sum(manifest),'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17');
const p=JSON.parse(manifest);
assert.equal(p.hashAlgorithm,'blake3');
function get(name,type,shape){
  const a=p.tensors[name],s=p.shards[a.shard];
  assert.equal(a.dtype,type);
  assert.deepEqual(a.shape,shape);
  const data=readFileSync(join(folder,s.filename));
  assert.equal(blake.hash(data).toString('hex'),s.hash);
  const b=data.subarray(a.offset,a.offset+a.size);
  assert.equal(b.length,a.size);
  return b;
}
const raw=Buffer.concat([get('model.final_input.query','F32',[2304]),
  get('model.layers.23.post_mlp_convolution.conv1d.weight','BF16',[2304,1,4])]);
assert.equal(raw.length,27648);
writeFileSync(file,raw,{flag:'wx',mode:0o600});
console.log(raw.length,sum(raw));
