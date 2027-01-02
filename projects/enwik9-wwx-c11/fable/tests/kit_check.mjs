// SPDX-License-Identifier: MIT
// Runs the transform kit's own preflight and trace packer on this build.
// Nothing here re-implements them. Usage: node tests/kit_check.mjs KIT BUILD,
// after `make check-release` has filled BUILD/release.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [kitArg, buildArg] = process.argv.slice(2);
assert(kitArg && buildArg, 'usage: node tests/kit_check.mjs KIT BUILD');
const kit = resolve(kitArg);
const build = resolve(buildArg);
const root = resolve(import.meta.dirname, '..');
const work = join(build, 'release');
const { preflight, checkFallback } = await import(pathToFileURL(join(kit, 'search.mjs')));
const { assemble, lookupSource } = await import(pathToFileURL(join(kit, 'trace.mjs')));

const MiB = 2 ** 20;
const HEADER = 32, TRAILER = 48;
const SETTINGS = ['-m', '18', '-w', '18', '-b', '524288'];
const sha = data => createHash('sha256').update(data).digest('hex');
// The numbers inside the first braces that follow `name` in `text`.
function entries(text, name) {
  const from = text.indexOf('{', text.indexOf(name));
  return text.slice(from, text.indexOf('}', from)).match(/\d+/g).map(Number);
}

function run(name, args) {
  const result = spawnSync(join(build, name), args, { maxBuffer: 256 * MiB });
  assert.ifError(result.error);
  assert.equal(result.status, 0, `${name} ${args.join(' ')}\n${result.stderr}`);
  return result.stderr.toString().trim().split('\n').map(line => JSON.parse(line));
}
function fresh(name) {
  const path = join(work, name);
  rmSync(path, { force: true });
  return path;
}

// 1. The cost table this build generates is the table the kit's packer uses.
const kitTable = entries(lookupSource(), 'GAMMA_NEG_LOG2_Q8_8[4096] =');
assert.equal(kitTable.length, 4096);
assert.deepEqual(entries(readFileSync(join(root, 'src/gamma_tables.c'), 'utf8'),
  'gamma_neg_log2_q8_8[GAMMA_PROB_ONE] ='), kitTable);

// 2. The manifest passes the kit's preflight for the slice it names, and the
//    preflight still refuses what it must.
const manifest = JSON.parse(readFileSync(join(root, 'candidates/tx_204.json'), 'utf8'));
const pages = readFileSync(join(work, 'pages.xml'));
const options = { root, rss: 512 * MiB, arena: 8 * MiB + 1, slice: sha(pages) };
const budget = preflight([manifest], options);
for (const change of [
  m => m.abi.external_binaries.push('helper'),
  m => m.abi.dec_source = 'candidates/tx_204_enc.c',
  m => m.abi.max_side_streams = 5,
  m => m.compile_gates.freestanding_nostdlib_clean = false,
  m => m.target_trace_motifs.slice_sha256 = sha(Buffer.from('another slice')),
]) {
  const changed = structuredClone(manifest);
  change(changed);
  assert.throws(() => preflight([changed], options));
}
assert.throws(() => preflight([manifest], { ...options, rss: 9200 * MiB }));

// 3. Baseline without the transform: release and research builds write the
//    same stream, and the kit packs the records against it.
const plain = fresh('plain.gmb'), traced = fresh('plain-traced.gmb');
const records = fresh('plain-records.bin'), coded = fresh('plain-coded.bin');
const [plainTotals] = run('gamma_b0', ['c', ...SETTINGS, join(work, 'pages.xml'), plain]);
const [, ledger] = run('gamma_b0_trace', [...SETTINGS, join(work, 'pages.xml'), traced, records, coded]);
const stream = path => readFileSync(path).subarray(HEADER, -TRAILER);
assert(readFileSync(coded).equals(pages), 'without a transform the model codes the input');
const { bytes, receipt } = assemble({
  raw: pages, records: readFileSync(records), release: stream(plain), traced: stream(traced),
  releaseBuild: readFileSync(join(build, 'gamma_b0')),
  traceBuild: readFileSync(join(build, 'gamma_b0_trace')), offset: 0, bits: 12,
});
assert.throws(() => assemble({
  raw: pages, records: readFileSync(records), release: stream(plain),
  traced: stream(plain).subarray(1), releaseBuild: Buffer.from('a'), traceBuild: Buffer.from('b'),
}));
writeFileSync(fresh('plain.gtrace'), bytes);
const footer = bytes.subarray(-32);
assert.equal(footer.readBigUInt64LE(0), BigInt(ledger.sum_loss_q8_8));
assert.equal(footer.readBigUInt64LE(16), BigInt(ledger.high_loss_bytes));

// 4. What the manifest says the transform is aimed at is in the trace: the
//    cost above baseline in spans whose commonest regime is one it names.
const regimes = new Set(manifest.target_trace_motifs.ctx_regimes);
const table = Number(bytes.readBigUInt64LE(32)), spans = bytes.readUInt32LE(40);
let targeted = 0, total = 0;
for (let i = 0; i < spans; ++i) {
  const excess = bytes.readUInt32LE(table + 16 * i + 12);
  total += excess;
  if (regimes.has(bytes[table + 16 * i + 6] & 15)) targeted += excess;
}
const targetedKb = targeted / 2048 / 1000;
assert(targetedKb >= manifest.target_trace_motifs.min_targeted_excess_kb,
  `targeted excess ${targetedKb} kB is below the manifest's floor`);

// 5. With the transform: every block uses it, within the manifest's limit on
//    raw fallbacks, and the archive is smaller than the baseline's.
const moved = fresh('moved.gmb');
const [movedTotals] = run('gamma_b0', ['c', ...SETTINGS, '-t', '204', join(work, 'pages.xml'), moved]);
checkFallback(manifest, { blocks: movedTotals.blocks, fallback_blocks: movedTotals.fallback_blocks[0] });
assert.throws(() => checkFallback(manifest, { blocks: 4, fallback_blocks: 1 }));
assert(movedTotals.archive_bytes < plainTotals.archive_bytes);

console.log(JSON.stringify({
  slice_sha256: options.slice, slice_bytes: pages.length,
  decode_budget_bytes: budget.decodeBytes, encode_budget_bytes: budget.encodeBytes,
  baseline_archive_bytes: plainTotals.archive_bytes, tx_204_archive_bytes: movedTotals.archive_bytes,
  trace_sha256: receipt.trace_sha256, estimated_minus_actual_bytes: receipt.delta_bytes,
  high_loss_spans: spans, excess_kb: total / 2048 / 1000, targeted_excess_kb: targetedKb,
}));
console.log('kit: cost table, preflight, same stream, packed trace and fallback limit PASS');
