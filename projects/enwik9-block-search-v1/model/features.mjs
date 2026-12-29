import { execFileSync, spawnSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const MODEL_DIR = path.dirname(fileURLToPath(import.meta.url));
export const FEATURES_C_PATH = path.join(MODEL_DIR, 'features.c');

export const STATIC_FEATURE_NAMES = Object.freeze([
  'log_block_bytes',
  'h1_bpb',
  'h2_bpb',
  'h1_minus_h2',
  'unique_bytes_ratio',
  'ascii_printable_ratio',
  'utf8_multibyte_ratio',
  'whitespace_ratio',
  'digit_ratio',
  'upper_ratio',
  'newline_ratio',
  'zero_byte_ratio',
  'run_len_ratio',
  'markup_delim_ratio',
  'xml_wiki_token_per_kb',
  'word_token_per_kb',
  'repeat_4b_4k',
  'repeat_4b_64k',
  'repeat_4b_512k',
  'repeat_8b_64k',
]);

export const PROBE_FEATURE_NAMES = Object.freeze([
  'probe_zlib1_bpb',
  'probe_zlib1_over_h2',
]);

export const ALL_FEATURE_NAMES = Object.freeze([
  ...STATIC_FEATURE_NAMES,
  ...PROBE_FEATURE_NAMES,
]);

export function sha256Buffer(buf) {
  return crypto.createHash('sha256').update(buf).digest('hex');
}

export function sha256File(filePath) {
  return sha256Buffer(fs.readFileSync(filePath));
}

export function featureSchemaIdentity({ includeProbe = true } = {}) {
  const names = includeProbe ? ALL_FEATURE_NAMES : STATIC_FEATURE_NAMES;
  const sourceSha256 = sha256File(FEATURES_C_PATH);
  const identity = {
    schema: 'enwik9.block-features.v1',
    include_probe: Boolean(includeProbe),
    probe_version: includeProbe ? process.versions.zlib : null,
    wrapper_sha256: sha256File(fileURLToPath(import.meta.url)),
    feature_names: names,
    features_c_sha256: sourceSha256,
  };
  return {
    ...identity,
    feature_schema_sha256: sha256Buffer(Buffer.from(JSON.stringify(identity))),
  };
}

export function compileFeaturesBinary({
  compiler = process.env.CC || 'cc',
  outDir = path.join(os.tmpdir(), 'enwik9-block-search-v1-model'),
} = {}) {
  fs.mkdirSync(outDir, { recursive: true });
  const srcHash = sha256File(FEATURES_C_PATH).slice(0, 12);
  const binPath = path.join(outDir, `features_${process.platform}_${process.arch}_${srcHash}`);
  if (!fs.existsSync(binPath)) {
    const tmpBin = `${binPath}.${process.pid}.tmp`;
    execFileSync(
      compiler,
      ['-O3', '-std=c11', '-Wall', '-Wextra', '-Werror', '-pedantic', FEATURES_C_PATH, '-lm', '-o', tmpBin],
      { stdio: ['ignore', 'pipe', 'pipe'] },
    );
    fs.renameSync(tmpBin, binPath);
  }
  return {
    binPath,
    compiler,
    features_c_sha256: sha256File(FEATURES_C_PATH),
    binary_sha256: sha256File(binPath),
  };
}

export function runZlib1Probe(buf) {
  const wall0 = process.hrtime.bigint();
  const cpu0 = process.cpuUsage();
  const compressed = zlib.deflateRawSync(buf, { level: 1 });
  const cpuDelta = process.cpuUsage(cpu0);
  const wallNs = Number(process.hrtime.bigint() - wall0);
  const cpuNs = (cpuDelta.user + cpuDelta.system) * 1000;
  const bpb = buf.length > 0 ? (compressed.length * 8) / buf.length : 0;
  return {
    probe_bytes: compressed.length,
    probe_zlib1_bpb: bpb,
    probe_wall_ns: wallNs,
    probe_cpu_ns: cpuNs,
  };
}

export function deriveFeatureRecord(rawStatic, probe = null) {
  const blockBytes = Number(rawStatic.block_bytes);
  const h1 = Number(rawStatic.h1_bpb);
  const h2 = Number(rawStatic.h2_bpb);
  const base = {
    block_bytes: blockBytes,
    log_block_bytes: Math.log2(Math.max(1, blockBytes)),
    h1_bpb: h1,
    h2_bpb: h2,
    h1_minus_h2: h1 - h2,
    unique_bytes_ratio: Number(rawStatic.unique_bytes_ratio),
    ascii_printable_ratio: Number(rawStatic.ascii_printable_ratio),
    utf8_multibyte_ratio: Number(rawStatic.utf8_multibyte_ratio),
    whitespace_ratio: Number(rawStatic.whitespace_ratio),
    digit_ratio: Number(rawStatic.digit_ratio),
    upper_ratio: Number(rawStatic.upper_ratio),
    newline_ratio: Number(rawStatic.newline_ratio),
    zero_byte_ratio: Number(rawStatic.zero_byte_ratio),
    run_len_ratio: Number(rawStatic.run_len_ratio),
    markup_delim_ratio: Number(rawStatic.markup_delim_ratio),
    xml_wiki_token_per_kb: Number(rawStatic.xml_wiki_token_per_kb),
    word_token_per_kb: Number(rawStatic.word_token_per_kb),
    repeat_4b_4k: Number(rawStatic.repeat_4b_4k),
    repeat_4b_64k: Number(rawStatic.repeat_4b_64k),
    repeat_4b_512k: Number(rawStatic.repeat_4b_512k),
    repeat_8b_64k: Number(rawStatic.repeat_8b_64k),
    extract_wall_ns: Number(rawStatic.extract_wall_ns || 0),
    extract_cpu_ns: Number(rawStatic.extract_cpu_ns || 0),
  };
  if (probe) {
    base.probe_bytes = Number(probe.probe_bytes);
    base.probe_zlib1_bpb = Number(probe.probe_zlib1_bpb);
    base.probe_zlib1_over_h2 = probe.probe_zlib1_bpb / Math.max(0.05, h2);
    base.probe_wall_ns = Number(probe.probe_wall_ns || 0);
    base.probe_cpu_ns = Number(probe.probe_cpu_ns || 0);
  }
  return base;
}

export function extractFeaturesFromBuffer(buf, { binPath = null, includeProbe = true } = {}) {
  const binary = binPath || compileFeaturesBinary().binPath;
  const wall0 = process.hrtime.bigint();
  const res = spawnSync(binary, ['--stdin'], {
    input: buf,
    maxBuffer: 4 * 1024 * 1024,
  });
  const spawnWallNs = Number(process.hrtime.bigint() - wall0);
  if (res.status !== 0) {
    throw new Error(`features binary failed (${res.status}): ${res.stderr?.toString('utf8') || ''}`);
  }
  const rawStatic = JSON.parse(res.stdout.toString('utf8').trim());
  const probe = includeProbe ? runZlib1Probe(buf) : null;
  const rec = deriveFeatureRecord(rawStatic, probe);
  rec.block_sha256 = sha256Buffer(buf);
  rec.total_feature_wall_ns = spawnWallNs + (probe ? probe.probe_wall_ns : 0);
  rec.total_feature_cpu_ns = rec.extract_cpu_ns + (probe ? probe.probe_cpu_ns : 0);
  return rec;
}

export function extractFeaturesBatchFromSlices(slices, { binPath = null, includeProbe = true } = {}) {
  if (!Array.isArray(slices) || slices.length === 0) {
    return [];
  }
  const binary = binPath || compileFeaturesBinary().binPath;
  for (const s of slices) {
    if (!Number.isSafeInteger(s.offset) || s.offset < 0 ||
        !Number.isSafeInteger(s.length) || s.length < 0 || /[\r\n\t]/.test(s.path)) {
      throw new Error('invalid feature slice');
    }
  }
  const batchInput = slices
    .map((s) => `${s.offset}\t${s.length}\t${s.path}`)
    .join('\n') + '\n';

  const wall0 = process.hrtime.bigint();
  const res = spawnSync(binary, ['--batch-measured'], {
    input: Buffer.from(batchInput, 'utf8'),
    maxBuffer: Math.max(4 * 1024 * 1024, slices.length * 1024),
  });
  const batchWallNs = Number(process.hrtime.bigint() - wall0);
  if (res.status !== 0) {
    throw new Error(`features batch failed (${res.status}): ${res.stderr?.toString('utf8') || ''}`);
  }
  const lines = res.stdout.toString('utf8').trim().split('\n');
  if (lines.length !== slices.length) {
    throw new Error(`features batch count mismatch: got ${lines.length}, expected ${slices.length}`);
  }

  const out = [];
  const fds = new Map();
  const c11AmortizedWallNs = Math.ceil(batchWallNs / slices.length);
  const nativeUsage = JSON.parse(res.stderr.toString('utf8'));
  if (!(nativeUsage.cpu_ns > 0 && nativeUsage.rss_bytes > 0))
    throw new Error('missing native batch resource metrics');
  try {
    for (let i = 0; i < slices.length; i++) {
      const s = slices[i];
      const rawStatic = JSON.parse(lines[i]);
      const sliceWall0 = process.hrtime.bigint();
      const sliceCpu0 = process.cpuUsage();
      let fd = fds.get(s.path);
      if (fd === undefined) {
        fd = fs.openSync(s.path, 'r');
        fds.set(s.path, fd);
      }
      const buf = Buffer.allocUnsafe(s.length);
      if (s.length > 0) {
        const read = fs.readSync(fd, buf, 0, s.length, s.offset);
        if (read !== s.length) {
          throw new Error(`short read for ${s.path}@${s.offset}: got ${read}, expected ${s.length}`);
        }
      }
      const probe = includeProbe ? runZlib1Probe(buf) : null;
      const blockSha = sha256Buffer(buf);
      if (s.block_sha256 !== undefined && s.block_sha256 !== blockSha) {
        throw new Error('feature block digest mismatch');
      }
      const sliceCpuDelta = process.cpuUsage(sliceCpu0);
      const sliceNodeWallNs = Number(process.hrtime.bigint() - sliceWall0);
      const sliceNodeCpuNs = (sliceCpuDelta.user + sliceCpuDelta.system) * 1000;

      const rec = deriveFeatureRecord(rawStatic, probe);
      rec.block_sha256 = blockSha;
      rec.offset = s.offset;
      rec.batch_amortized_c11_wall_ns = c11AmortizedWallNs;
      rec.batch_c11_cpu_ns = nativeUsage.cpu_ns;
      rec.batch_c11_rss_bytes = nativeUsage.rss_bytes;
      rec.node_slice_wall_ns = sliceNodeWallNs;
      rec.node_slice_cpu_ns = sliceNodeCpuNs;
      // Full end-to-end feature overhead: amortized C11 spawn+file-read+extract wall + Node read/hash/probe wall
      rec.total_feature_wall_ns = c11AmortizedWallNs + sliceNodeWallNs;
      rec.total_feature_cpu_ns = Math.ceil(nativeUsage.cpu_ns / slices.length) + sliceNodeCpuNs;
      out.push(rec);
    }
  } finally {
    for (const fd of fds.values()) {
      fs.closeSync(fd);
    }
  }
  return out;
}

export function featureVector(record, featureNames = ALL_FEATURE_NAMES) {
  const vec = new Array(featureNames.length);
  for (let i = 0; i < featureNames.length; i++) {
    const name = featureNames[i];
    const v = Number(record[name]);
    if (!Number.isFinite(v)) {
      throw new Error(`non-finite feature "${name}": ${record[name]}`);
    }
    vec[i] = v;
  }
  return vec;
}
