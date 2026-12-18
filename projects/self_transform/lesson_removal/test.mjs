import assert from 'node:assert/strict';
import test from 'node:test';
import {archive, observe, start} from '../inkling_warp_v16/memory.mjs';
import {remove, restore} from './lesson.mjs';

const id = {model: '01'.repeat(32), job: '02'.repeat(32), role: '03'.repeat(32), kind: 'medium'};
const raw = Buffer.from(new Float32Array(2304 * 6).fill(0.125).buffer);
function files(order) {
  return [0, 1].map(field => {
    const key = {...id, field};
    let file = archive(start(key));
    for (const i of order) {
      const turn = observe(key, file, i - 1, raw);
      file = archive(turn.correct(String((i + field) % 2)));
    }
    return file;
  });
}
const pair = files([0, 1, 2]);

test('removal matches re-teaching, even when nested', () => {
  const one = remove(pair, id, 1);
  const two = remove(one.next, id, 0);
  const three = remove(two.next, id, 0);
  assert.deepEqual(one.next, files([0, 2]));
  assert.deepEqual(three.next, files([]));
  assert.throws(() => remove(three.next, id, 0));
  const last = restore(three.next, id, three.ticket);
  assert.deepEqual(restore(restore(last, id, two.ticket), id, one.ticket), pair);
  assert.deepEqual(pair, files([0, 1, 2]));
});

test('reject the wrong job, role, digest, count, field or position', () => {
  for (const k of ['model', 'job', 'role']) {
    assert.throws(() => remove(pair, {...id, [k]: '04'.repeat(32)}, 0));
  }
  for (const i of [-1, 1.5, 3]) assert.throws(() => remove(pair, id, i));
  assert.throws(() => remove([...pair].reverse(), id, 0));
  assert.throws(() => remove([pair[0], files([0])[1]], id, 0));
  const broken = files([0, 1, 2]);
  broken[0].data[120] ^= 1;
  assert.throws(() => remove(broken, id, 1));
  assert.throws(() => remove([archive(broken[0].data), pair[1]], id, 1));
});

test('reject stale reversal or a damaged lesson', () => {
  const {next, ticket} = remove(pair, id, 1);
  assert.throws(() => restore(pair, id, ticket));
  assert.throws(() => restore(remove(pair, id, 0).next, id, ticket));
  assert.throws(() => restore(next, id, {...ticket, index: 0}));
  ticket.pieces[0][22] ^= 1;
  assert.throws(() => restore(next, id, ticket));
});
