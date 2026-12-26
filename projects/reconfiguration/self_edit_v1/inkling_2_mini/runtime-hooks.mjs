import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { open } from 'node:fs/promises';
import { join } from 'node:path';
import { float32ToFloat16 } from '../formats/float16.js';

const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const channels = ['q', 'k', 'v', 'mlp'];
const grid = [-0.125, -0.0625, 0, 0.0625, 0.125];
const zero = Array(8).fill(0);
const captures = new Map();
const zeroMessages = new Map();
let suppressMessages = false;
let submissions = 0;

export function captureMessageProjection(name, weight, device) {
  if (!/^model\.layers\.(?:[6-9]|1[0-7])\.(?:q|k|v|mlp)_message_gate\.message_gate_proj\.weight$/.test(name)) return;
  assert(!captures.has(name), `Duplicate recurrent matrix ${name}`);
  assert.deepEqual(weight.shape, [2304, 64]);
  assert.equal(weight.layout, 'row');
  assert(['f32', 'f16', 'bf16'].includes(weight.dtype), `Unsupported resident dtype: ${weight.dtype}`);
  assert.deepEqual(Object.keys(weight.materializations ?? {}), [weight.dtype], 'Unexpected resident alternate weight');
  assert.equal(weight.materializations[weight.dtype].buffer, weight.buffer);
  captures.set(name, { weight, device });
}

export function incomingMessage(buffer, device) {
  if (!zeroMessages.has(buffer.size)) {
    zeroMessages.set(buffer.size, device.createBuffer({
      label: 'private_inkling_zero_message', size: buffer.size, usage: GPUBufferUsage.STORAGE,
    }));
  }
  return suppressMessages ? zeroMessages.get(buffer.size) : buffer;
}

export function traceSchedule(steps) {
  assert.equal(steps.length, 48);
  for (const [i, step] of steps.entries()) {
    const weight = i < 6 ? i : i >= 42 ? i - 24 : 6 + (i - 6) % 12;
    const slot = i < 18 ? i : i >= 42 ? i - 24 : i + 6;
    assert.equal(step.weightLayerId, weight);
    assert.equal(step.stateSlotId, slot);
    assert.equal(step.readsPriorPass, i >= 18 && i < 42);
  }
  submissions += 1;
}

export const scheduleCalls = () => submissions;
export function setMessageSuppression(value) {
  suppressMessages = value;
}

export async function readRecurrentWeights(directory, inventory) {
  assert.equal(captures.size, 48);
  const sources = new Map();
  for (const target of inventory.targets) {
    const file = await open(join(directory, target.shard), 'r');
    try {
      const bytes = Buffer.alloc(target.size);
      const { bytesRead } = await file.read(bytes, 0, target.size, target.offset);
      assert.equal(bytesRead, target.size);
      assert(captures.has(target.name));
      sources.set(target.name, { bytes, coefficient: Number(target.coefficient[0]) * 4 + channels.indexOf(target.coefficient.slice(2)) });
    } finally {
      await file.close();
    }
  }
  return sources;
}

function renderMatrix(bytes, delta, dtype) {
  const count = bytes.length / 2;
  const bf16 = Buffer.alloc(bytes.length);
  const upload = dtype === 'f32' ? new Float32Array(count) : new Uint16Array(count);
  const scratch = new DataView(new ArrayBuffer(4));
  for (let index = 0; index < count; index++) {
    const word = bytes.readUInt16LE(index * 2);
    scratch.setUint32(0, word << 16);
    scratch.setFloat32(0, scratch.getFloat32(0) * (1 + delta));
    const product = scratch.getUint32(0);
    const rounded = (product + 0x7fff + ((product >>> 16) & 1)) >>> 16;
    bf16.writeUInt16LE(rounded, index * 2);
    scratch.setUint32(0, rounded << 16);
    const roundedValue = scratch.getFloat32(0);
    assert(Number.isFinite(roundedValue));
    upload[index] = dtype === 'f32' ? roundedValue : dtype === 'f16' ? float32ToFloat16(roundedValue) : rounded;
  }
  return { bf16, upload };
}

export async function activateOverlay(sources, coefficients = zero) {
  assert.equal(coefficients.length, 8);
  assert(coefficients.every(value => grid.includes(value)), 'Out of grid');
  const streams = [];
  for (const [name, { bytes, coefficient }] of sources) {
    const { weight, device } = captures.get(name);
    const { bf16, upload } = renderMatrix(bytes, coefficients[coefficient], weight.dtype);
    if (coefficients[coefficient] === 0) assert(bf16.equals(bytes), 'Zero delta changed BF16');
    assert(weight.buffer.usage & GPUBufferUsage.COPY_DST);
    assert(weight.buffer.size >= upload.byteLength, 'Resident buffer is smaller than its declared tensor');
    device.queue.writeBuffer(weight.buffer, 0, upload);
    streams.push({ name, baseSha256: sha(bytes), replacementSha256: sha(bf16), residentDtype: weight.dtype });
  }
  await captures.values().next().value.device.queue.onSubmittedWorkDone();
  return { coefficients, sha256: sha(JSON.stringify(streams)), streams };
}

export function closeHooks() {
  for (const buffer of zeroMessages.values()) buffer.destroy();
  zeroMessages.clear();
  captures.clear();
  suppressMessages = false;
}
