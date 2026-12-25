// Doppler's own Q4_K bytes for the attention matrices, the output head and the embedding, a few rows at a time.
// node make_dense.mjs DOPPLER CHECKPOINT OUT [--test]   Reads the checkpoint, writes only into the new folder OUT.
import { createHash } from 'node:crypto';
import { closeSync, mkdirSync, openSync, readFileSync, readSync, writeFileSync, writeSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [doppler, root, out] = process.argv.slice(2);
const { quantizeToQ4KMRowWise, dequantizeQ4KMRowWise } = await import(pathToFileURL(resolve(doppler, 'src/converter/quantizer.js')));
const ROWS = 256;
const wanted = /^(lm_head\.weight|model\.embed_tokens\.weight|model\.layers\.\d+\.self_attn\.([qkvo]_proj\.linear|o_proj\.gate_proj)\.weight)$/;

export function widen(bytes) { // BF16 to F32, exact
  const half = new Uint16Array(bytes.buffer, bytes.byteOffset, bytes.length / 2), wide = new Uint32Array(half.length);
  for (let i = 0; i < half.length; i++) wide[i] = half[i] << 16;
  return new Float32Array(wide.buffer);
}

if (process.argv[5] === '--test') { // made-up numbers: writes a matrix, its bytes and Doppler's reading of them for test_smaller.py
  mkdirSync(out);
  const rows = 64, cols = 2304, x = new Float32Array(rows * cols);
  let s = 1; const next = () => (s = (s * 48271) % 2147483647) / 2147483647;
  for (let i = 0; i < x.length; i++) x[i] = 0.01 * Math.sqrt(-2 * Math.log(next())) * Math.cos(2 * Math.PI * next());
  const t = performance.now(), q = quantizeToQ4KMRowWise(x, [rows, cols]).quantized;
  console.log('million weights a second', (x.length / (performance.now() - t) / 1e3).toFixed(2));
  writeFileSync(`${out}/x.bin`, x); writeFileSync(`${out}/q.bin`, q); writeFileSync(`${out}/y.bin`, dequantizeQ4KMRowWise(q, [rows, cols]));
  process.exit();
}

const manifest = JSON.parse(readFileSync(`${root}/manifest.json`)), index = {};
mkdirSync(out);
for (const [name, x] of Object.entries(manifest.tensors)) {
  if (!wanted.test(name)) continue;
  if (x.dtype !== 'BF16' || x.shape.length !== 2) throw new Error(`unexpected ${name}`);
  const [rows, cols] = x.shape, spans = x.spans ?? [x], fd = openSync(`${out}/${name}.q4k`, 'wx'), hash = createHash('sha256');
  const pull = (start, count) => { // bytes start..start+count of one tensor, across shards
    const buf = Buffer.from(new ArrayBuffer(count)); let pos = 0;
    for (const p of spans) {
      const a = Math.max(start, pos), b = Math.min(start + count, pos + p.size);
      if (a < b) {
        const f = openSync(`${root}/${manifest.shards[p.shardIndex ?? p.shard].filename}`, 'r');
        if (readSync(f, buf, a - start, b - a, p.offset + a - pos) !== b - a) throw new Error(`short read ${name}`);
        closeSync(f);
      }
      pos += p.size;
    }
    if (pos !== x.size) throw new Error(`size ${name}`);
    return buf;
  };
  let error = 0, power = 0, size = 0;
  for (let r = 0; r < rows; r += ROWS) {
    const n = Math.min(ROWS, rows - r), f = widen(pull(r * cols * 2, n * cols * 2)), q = quantizeToQ4KMRowWise(f, [n, cols]).quantized;
    const y = dequantizeQ4KMRowWise(q, [n, cols]);
    for (let i = 0; i < f.length; i++) { error += (y[i] - f[i]) ** 2; power += f[i] ** 2; }
    writeSync(fd, q); hash.update(q); size += q.length;
  }
  closeSync(fd);
  index[name] = { shape: x.shape, bytes: size, sha256: hash.digest('hex'), change: Math.sqrt(error / power) };
  console.log(name, size, index[name].change.toFixed(4));
}
writeFileSync(`${out}/index.json`, JSON.stringify({ format: 'Q4_K, by row', model: manifest.modelId, tensors: index }, null, 1), { flag: 'wx' });
console.log('done', Object.keys(index).length);
