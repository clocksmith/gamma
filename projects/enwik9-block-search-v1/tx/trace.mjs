import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const sha = data => createHash('sha256').update(data).digest();
const high = 768, base = 102, gap = 2;

export function lookupSource() {
  const values = Array.from({ length: 4096 }, (_, q) =>
    q ? Math.round(-Math.log2(q / 4096) * 256) : 3328);
  return '#include "gamma_trace.h"\nconst uint16_t GAMMA_NEG_LOG2_Q8_8[4096] = {\n' +
    values.join(',') + '\n};\n';
}

// Grow only through the last high byte. Split before a bridge would overflow
// uint16_t. Unbridged low bytes still count in the footer.
function* spans(records) {
  const size = records.length / 4;
  const loss = i => records.readUInt16LE(4 * i);
  const freq = new Uint16Array(256);
  for (let start = 0; start < size;) {
    if (loss(start) < high) { start++; continue; }
    let end = start + 1;
    for (let i = end; i < size && i - start < 65535 && i - end <= gap; i++) {
      if (loss(i) >= high) end = i + 1;
    }
    let sum = 0, excess = 0, mask = 0, mode = 0;
    freq.fill(0);
    for (let i = start; i < end; i++) {
      const tag = records[4*i+3];
      sum += loss(i);
      excess += Math.max(0, loss(i) - base);
      mask |= records[4*i+2];
      freq[tag]++;
      if (freq[tag] > freq[mode] || (freq[tag] === freq[mode] && tag < mode)) mode = tag;
    }
    const row = Buffer.alloc(16);
    row.writeUInt32LE(start);
    row.writeUInt16LE(end-start, 4);
    row[6] = mode;
    row[7] = mask;
    row.writeUInt32LE(sum, 8);
    row.writeUInt32LE(excess, 12);
    yield row;
    start = end;
  }
}

// Offline only. Both coded streams must contain arithmetic bytes alone.
export function assemble({ raw, records, release, traced, releaseBuild, traceBuild,
                           offset = 0, bits = 12 }) {
  assert(raw.length && Number.isSafeInteger(offset) && offset >= 0 &&
         offset + raw.length <= 1_000_000_000);
  assert([12, 16].includes(bits));
  assert.equal(records.length, 4 * raw.length);
  assert(release.length && release.equals(traced), 'trace changed coded bytes');
  assert(releaseBuild.length && traceBuild.length);
  let total = 0, hot = 0;
  for (let i = 0; i < records.length; i += 4) {
    const loss = records.readUInt16LE(i);
    assert(loss <= 8 * 3072, 'impossible 12-bit cost');
    total += loss;
    if (loss >= high) hot++;
  }
  const table = Buffer.concat([...spans(records)]);
  const header = Buffer.alloc(96);
  header.write('GMTRAC01');
  header.writeUInt16LE(1, 8);
  header.writeUInt16LE(4, 10);
  header.writeUInt16LE(bits, 12);
  header.writeUInt16LE(table.length ? 2 : 0, 14);
  header.writeBigUInt64LE(BigInt(offset), 16);
  header.writeBigUInt64LE(BigInt(raw.length), 24);
  header.writeBigUInt64LE(table.length ? BigInt(96 + records.length) : 0n, 32);
  header.writeUInt32LE(table.length / 16, 40);
  header.writeUInt32LE(base, 44);
  sha(releaseBuild).copy(header, 48, 0, 16);
  sha(raw).copy(header, 64);
  const footer = Buffer.alloc(32);
  footer.writeBigUInt64LE(BigInt(total));
  footer.writeBigUInt64LE(BigInt(release.length), 8);
  footer.writeBigUInt64LE(BigInt(hot), 16);
  footer.write('GMTREND1', 24);
  const bytes = Buffer.concat([header, records, table, Buffer.alloc(records.length % 8), footer]);
  const receipt = {
    release_sha256: sha(releaseBuild).toString('hex'), trace_build_sha256: sha(traceBuild).toString('hex'),
    coded_sha256: sha(release).toString('hex'), trace_sha256: sha(bytes).toString('hex'),
    delta_bytes: total / 2048 - release.length,
  };
  return { bytes, receipt };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [command, out, ...inputs] = process.argv.slice(2);
  if (command === 'lut') {
    writeFileSync(out, lookupSource());
  } else {
    assert(command === 'pack' && inputs.length === 8,
      'pack OUT RAW RECORDS RELEASE_STREAM TRACE_STREAM RELEASE_BIN TRACE_BIN OFFSET BITS');
    const [raw, records, release, traced, releaseBuild, traceBuild] =
      inputs.slice(0, 6).map(path => readFileSync(path));
    const { bytes, receipt } = assemble({ raw, records, release, traced, releaseBuild,
                                         traceBuild, offset: Number(inputs[6]), bits: Number(inputs[7]) });
    writeFileSync(out, bytes, { flag: 'wx' });
    console.log(JSON.stringify(receipt));
  }
}
