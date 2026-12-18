// Pure paired edits. Callers decide whether to replace either active file.
// A reversal ticket contains the deleted lesson and belongs in private memory.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {archive, count} from '../inkling_warp_v16/memory.mjs';

const header = 112, trailer = 32, stride = 8 + 1920;

function validate(pair, identity) {
  assert.equal(identity.kind, 'medium');
  assert.equal(pair.length, 2);
  const sizes = pair.map((file, field) => count(file, {...identity, field}));
  assert.equal(sizes[0], sizes[1]);
  return sizes[0];
}

function edit(data, offset, skip, piece, size) {
  const body = Buffer.concat([data.subarray(0, offset), piece,
    data.subarray(offset + skip, -trailer)]);
  body.writeUInt16LE(size, 6);
  return archive(Buffer.concat([body, createHash('sha256').update(body).digest()]));
}

const hashes = pair => pair.map(file => file.approved);

export function remove(pair, identity, index) {
  const size = validate(pair, identity);
  assert(Number.isInteger(index) && index >= 0 && index < size);
  const offset = header + index * stride;
  const pieces = pair.map(({data}) => Buffer.from(data.subarray(offset, offset + stride)));
  const next = pair.map(({data}) => edit(data, offset, stride, Buffer.alloc(0), size - 1));
  assert.equal(validate(next, identity), size - 1);
  return {next, ticket: {index, pieces, before: hashes(pair), after: hashes(next)}};
}

export function restore(pair, identity, ticket) {
  const size = validate(pair, identity);
  const {index, pieces, before, after} = ticket;
  assert.deepEqual(hashes(pair), after);
  assert(Number.isInteger(index) && index >= 0 && index <= size && size < 16);
  const next = pair.map(({data}, field) => {
    assert(Buffer.isBuffer(pieces[field]) && pieces[field].length === stride);
    return edit(data, header + index * stride, 0, pieces[field], size + 1);
  });
  assert.deepEqual(hashes(next), before);
  assert.equal(validate(next, identity), size + 1);
  return next;
}
