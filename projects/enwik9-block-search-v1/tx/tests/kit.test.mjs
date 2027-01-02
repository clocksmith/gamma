import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { checkFallback, preflight } from '../search.mjs';
import { lookupSource, assemble } from '../trace.mjs';

const root = resolve(import.meta.dirname, '..');
const manifest = JSON.parse(readFileSync(join(root, 'candidates/runs.json')));
const options = { root, rss: 9000 * 2**20, arena: 2**23 + 64,
  slice: createHash('sha256').update(Buffer.alloc(4096, 65)).digest('hex') };
const cc = process.env.CC || 'cc';
const flags = ['-std=c11', '-Wall', '-Wextra', '-Wpedantic', '-Werror', '-Iinclude'];
function run(bin, args, input) {
  const p = spawnSync(bin, args, { cwd: root, input, maxBuffer: 16 * 1024**2,
    env: { ...process.env, UBSAN_OPTIONS: 'halt_on_error=1' } });
  assert.ifError(p.error);
  assert.equal(p.status, 0, bin + ' ' + args.join(' ') + '\n' + p.stderr.toString().slice(0, 1500));
  return p;
}
function temp(t) {
  const dir = mkdtempSync(join(tmpdir(), 'gamma-tx-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return name => join(dir, name);
}

test('candidate checks bind the slice and include both memory peaks', t => {
  const report = preflight([manifest], options);
  assert.equal(report.encodeBytes, options.rss + 3 * options.arena + 8388608);
  for (const change of [
    m => m.abi.external_binaries.push('helper'),
    m => m.abi.dec_source = '../bad.c',
    m => m.abi.enc_symbol = 'other',
    m => m.abi.enc_scratch_bytes = 2**30,
    m => m.abi.max_side_streams = 5,
    m => m.domain_id = 0,
    m => m.compile_gates.ubsan_asan_s_dev_required = false,
    m => m.compile_gates.max_fallback_block_ratio = 0.2,
    m => m.target_trace_motifs.slice_sha256 = createHash('sha256').digest('hex'),
  ]) {
    const m = structuredClone(manifest);
    change(m);
    assert.throws(() => preflight([m], options));
  }
  assert.throws(() => preflight([manifest, manifest], options));
  assert.throws(() => preflight([manifest], { ...options, rss: 9200 * 2**20 }));
  const path = temp(t);
  mkdirSync(path('candidates'));
  writeFileSync(path(manifest.abi.dec_source), '#include <math.h>\nvoid runs_decode(void);');
  assert.throws(() => preflight([manifest], { ...options, root: path('') }), /header/);
});

test('reverse chain, raw fallback, short writes and malformed frames under sanitizers', t => {
  preflight([manifest], options);
  const path = temp(t);
  const dec = ['src/gamma_tx_chain_dec.c', manifest.abi.dec_source];
  run(cc, [...flags, '-Os', '-ffreestanding', '-fno-builtin', '-fno-fast-math',
    '-nostdlib', '-static', '-Wl,-e,gamma_tx_chain_decode_block', ...dec, '-o', path('inverse')]);
  assert.equal(run('nm', ['-u', path('inverse')]).stdout.length, 0);
  run(cc, [...flags, '-O1', '-fsanitize=address,undefined', '-no-pie', ...dec,
    'src/gamma_tx_chain_enc.c', manifest.abi.enc_source, 'tests/chain.c', '-o', path('check')]);
  run(path('check'), []);
});

test('same coded stream with and without trace, merged spans and LE totals', t => {
  const path = temp(t);
  writeFileSync(path('lut.c'), lookupSource());
  run(cc, [...flags, '-Os', 'tests/predict.c', '-o', path('release')]);
  run(cc, [...flags, '-Os', '-DGAMMA_TRACE_RESIDUAL', 'tests/predict.c', path('lut.c'), '-o', path('trace')]);
  assert.doesNotMatch(run('nm', [path('release')]).stdout.toString(), /gamma_trace|GAMMA_NEG_LOG/);
  const args = raw => {
    const baseline = run(path('release'), [], raw);
    const trace = run(path('trace'), [], raw);
    assert.equal(baseline.stderr.length, 0);
    return { raw, records: trace.stderr, release: baseline.stdout, traced: trace.stdout,
      releaseBuild: readFileSync(path('release')), traceBuild: readFileSync(path('trace')), bits: 16 };
  };
  const sample = args(Buffer.from([1,0,0,2,0,0,0,4,0]));
  const { bytes } = assemble(sample);
  assert.equal(bytes.length, 96 + 36 + 32 + 4 + 32);
  assert.equal(bytes.readUInt32LE(40), 2);
  assert.equal(bytes.readBigUInt64LE(32), 132n);
  assert.deepEqual([...bytes.subarray(96,104)], [0,12,1,39,0,0,0,39]);
  assert.deepEqual([...bytes.subarray(136,140)], [4,0,39,3]);
  assert.equal(bytes.readUInt32LE(144), 2 * (3072-102));
  assert.equal(bytes.readBigUInt64LE(bytes.length-32), 9216n);
  assert.equal(bytes.readBigUInt64LE(bytes.length-24), BigInt(sample.release.length));
  assert.equal(bytes.readBigUInt64LE(bytes.length-16), 3n);
  assert.equal(bytes.subarray(-8).toString(), 'GMTREND1');
  assert.throws(() => assemble({ ...sample, traced: Buffer.alloc(2) }));
  assert.throws(() => assemble({ ...sample, records: sample.records.subarray(1) }));
  const cold = assemble(args(Buffer.alloc(100))).bytes;
  assert.equal(cold.readBigUInt64LE(32), 0n);
  const hot = assemble(args(Buffer.alloc(65536, 255))).bytes;
  assert.equal(hot.readUInt32LE(40), 2);
  const off = Number(hot.readBigUInt64LE(32));
  assert.equal(hot.readUInt16LE(off+4), 65535);
  assert.equal(hot.readUInt16LE(off+20), 1);
});

test('stream control retains snapped tail, counts fallback and rejects missing end marker', t => {
  preflight([manifest], options);
  const path = temp(t);
  const common = [...flags, '-O2', 'control.c', 'src/gamma_tx_chain_dec.c', manifest.abi.dec_source];
  run(cc, [...common, '-DCONTROL_ENCODE', 'src/gamma_tx_chain_enc.c',
           manifest.abi.enc_source, '-o', path('encode')]);
  run(cc, [...common, '-o', path('decode')]);
  const src = Buffer.alloc(10_000_000, 65);
  const split = 2**23 - 250;
  src.write('</page>', split-7);
  for (let i = split; i < src.length; ++i) src[i] = i % 2;
  const encoded = run(path('encode'), [], src);
  const stats = JSON.parse(encoded.stderr);
  assert.deepEqual(stats, { blocks: 2, fallback_blocks: 1 });
  assert.throws(() => checkFallback(manifest, stats), /fallback ratio/);
  const fixture = run(path('encode'), [], Buffer.alloc(4096, 65));
  checkFallback(manifest, JSON.parse(fixture.stderr));
  assert(run(path('decode'), [], fixture.stdout).stdout.equals(Buffer.alloc(4096, 65)));
  assert.equal(encoded.stdout.readUInt32LE(5), split);
  assert.equal(encoded.stdout[8 + encoded.stdout.readUInt32LE()], 1);
  assert(run(path('decode'), [], encoded.stdout).stdout.equals(src));
  const truncated = spawnSync(path('decode'), [], {
    input: encoded.stdout.subarray(0, -1), stdio: ['pipe', 'ignore', 'pipe'],
  });
  assert.equal(truncated.status, 1);
  assert.equal(run(path('decode'), [], run(path('encode'), [], Buffer.alloc(0)).stdout).stdout.length, 0);
});
