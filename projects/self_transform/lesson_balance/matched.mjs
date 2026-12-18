// Re-evaluate every matched pure subset directly in the frozen JavaScript reader.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {inflateSync} from 'node:zlib';
import {archive, count, hex, observe} from '../inkling_warp_v16/memory.mjs';

const path = name => fileURLToPath(new URL(name, import.meta.url));
const pins = data => Object.fromEntries(data.toString().trim().split('\n').map(line => line.split(/\s+/).reverse()));
const [folder, votes] = process.argv.slice(2);
const first = process.hrtime.bigint();
const src = '../inkling_warp_v16/receipts/queues/plain';
for (const [file, hash] of Object.entries(pins(readFileSync(path('INPUTS.sha256'))))) {
  if (!file.endsWith('grades.jsonl')) assert.equal(hex(readFileSync(path(file))), hash);
}
const read = name => execFileSync('unzip', ['-p', path(src+'.zip'), 'stream/'+name], {maxBuffer: 1<<26});
const manifest = pins(read('checks.sha256'));
const input = read('events.jsonl');
assert.equal(hex(input), manifest['events.jsonl']);
const events = input.toString().trimEnd().split('\n').map(line => JSON.parse(line));
const rows = events.filter(x => x.event === 'predicted' && !x.repeat);
const samples = readFileSync(join(folder, 'samples.f32'));
assert.equal(hex(samples), manifest['samples.f32']);
const config = JSON.parse(readFileSync(path(src+'.json')));
const packed = inflateSync(readFileSync(votes));
assert.equal(packed.length, 20 * 65536 * 2);
const jobs = Object.keys(config.jobs).sort();
assert.equal(jobs.length, 20);
const width = 1928;
let tested = 0;
const begin = process.hrtime.bigint();

function kept(data, bits) {
  const n = bits.length;
  const buf = Buffer.concat([data.subarray(0, 112),
    ...bits.map(i => data.subarray(112 + width*i, 112 + width*(i+1)))]);
  buf.writeUInt16LE(n, 6);
  return archive(Buffer.concat([buf, createHash('sha256').update(buf).digest()]));
}

for (const [j, job] of jobs.entries()) {
  const group = rows.filter(r => r.job === job);
  const train = group.slice(0, 16);
  const test = group.slice(16);
  assert.equal(test.length, 8);
  const changed = train.map(r => r.fields.map(f => f.chosen).join('') !== config.feedback[r.i]);
  const k = changed.filter(Boolean).length;
  assert(k >= 1 && k <= 8);
  const identity = {model: events[0].model, role: config.profile, job: config.jobs[job], kind: 'medium'};
  const pair = [0, 1].map(field => {
    const name = 'catalog/'+job+'-'+field+'-medium.bin';
    const data = readFileSync(join(folder, name));
    assert.equal(hex(data), manifest[name]);
    assert.equal(count(archive(data), {...identity, field}), 16);
    return data;
  });
  for (let mask = 1; mask < 65536; mask++) {
    const bits = [];
    for (let b = 0; b < 16; b++) if (mask & (1 << b)) bits.push(b);
    if (bits.length !== k || !bits.every(b => changed[b] === changed[bits[0]])) continue;
    const files = pair.map(data => kept(data, bits));
    let word = 0;
    for (const [i, r] of test.entries()) {
      for (const field of [0, 1]) {
        const [no, yes] = r.fields[field].scores;
        const len = 6*2304*4, offset = r.offset + field*len;
        const out = observe({...identity, field}, files[field], yes-no, samples.subarray(offset, offset+len));
        word |= Number(out.vote) << (i+8*field);
      }
    }
    assert.equal(packed.readUInt16LE(2*(j*65536+mask)), word, job+' '+mask);
    tested++;
  }
  console.error(job, tested);
}
assert.equal(tested, 4738);
const end = process.hrtime.bigint();
console.log(JSON.stringify({node: process.version, raw_sha256: hex(packed), subsets: tested,
  requests: tested*8, total_ns: Number(end-first), verify_ns: Number(end-begin),
  maxRSS_KiB: process.resourceUsage().maxRSS}));
