// usage: PARSER=.../response-parser.js node --test test_grade.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { key, mark, parser, settle } from './grade.mjs';

const parse = await parser(process.env.PARSER);
const right = (accept, text) => mark(parse, accept, text).right;
const head = [[{ name: 'Head', args: { path: '/core/a.js', lines: 5 } }], [{ name: 'ReadFile', args: { path: '/core/a.js', startLine: 1, endLine: 5 } }]];
const call = (name, ...lines) => ['REPLOID/0', '', 'TOOL: ' + name, ...lines].join('\n');

test('either accepted call is right, and a different number is not', () => {
  assert(right(head, call('Head', 'path: /core/a.js', 'lines: 5')));
  assert(right(head, call('ReadFile', 'path: /core/a.js', 'startLine: 1', 'endLine: 5')));
  assert(!right(head, call('Head', 'path: /core/a.js', 'lines: 6')));
  assert(!right(head, call('Head', 'path: /core/a.js')));
});
test('a fence, a missing header, vfs: and a repeated default do not matter', () => {
  assert(right(head, '```\n' + call('Head', 'path: core/a.js', 'lines: 5') + '\n```'));
  assert(right(head, 'TOOL: ReadFile\npath: vfs:/core/a.js\nstartLine: 1\nendLine: 5\nmode: text\nbackend: vfs'));
});
test('unknown tools, unknown arguments and missing ones are wrong', () => {
  assert.match(mark(parse, head, call('ShowLines', 'path: /core/a.js')).why, /no such tool/);
  assert.match(mark(parse, head, call('Head', 'path: /core/a.js', 'count: 5')).why, /unknown argument/);
  assert.match(mark(parse, head, call('Head', 'lines: 5')).why, /missing path/);
  assert.match(mark(parse, head, 'I would read the file.').why, /no call/);
});
test("the names that the tool's code also takes are right", () => {
  const move = [[{ name: 'MoveFile', args: { source: '/shadow/a', target: '/shadow/b' } }]];
  assert(right(move, call('MoveFile', 'from: /shadow/a', 'to: /shadow/b', 'overwrite: true')));
  assert(!right(move, call('MoveFile', 'from: /shadow/a', 'to: /shadow/b', 'overwrite: false')));
});
test('edits: order and count matter, the old spelling does not', () => {
  const edit = [[{ name: 'EditFile', args: { path: '/shadow/a', patch: [{ find: 'x', replace: 'y' }] } }]];
  assert(right(edit, call('EditFile', 'path: /shadow/a', 'patch: [{"find": "x", "replace": "y", "count": 1}]')));
  assert(right(edit, call('EditFile', 'path: /shadow/a', 'operations: [{"match": "x", "replacement": "y"}]')));
  assert(!right(edit, call('EditFile', 'path: /shadow/a', 'patch: [{"find": "x", "replace": "y", "count": 0}]')));
});
test('two calls must come in order', () => {
  const two = [[{ name: 'ListTools', args: {} }, { name: 'SwarmListPeers', args: {} }]];
  assert(right(two, 'REPLOID/0\n\nTOOL: ListTools\n\nTOOL: SwarmListPeers'));
  assert(!right(two, 'REPLOID/0\n\nTOOL: SwarmListPeers\n\nTOOL: ListTools'));
  assert(!right(two, 'REPLOID/0\n\nTOOL: ListTools'));
});
test('text of several lines, OPFS and worker ids', () => {
  const write = [[{ name: 'WriteFile', args: { path: '/artifacts/n.md', content: 'one\ntwo' } }]];
  assert(right(write, call('WriteFile', 'path: /artifacts/n.md', 'content <<EOF', 'one', 'two', 'EOF')));
  assert.deepEqual(settle({ name: 'ReadFile', args: { path: 'opfs:/a' } }), settle({ name: 'ReadFile', args: { path: '/a', backend: 'opfs' } }));
  assert.deepEqual(settle({ name: 'AwaitWorkers', args: { workerIds: ['b', 'a'] } }), settle({ name: 'AwaitWorkers', args: { workerIds: ['a', 'b'] } }));
});
test('it reads arguments as the tools do', () => {
  const s = (name, args) => settle({ name, args });
  assert.deepEqual(s('Promote', { from: '/shadow/a.js', to: '/self/a.js', tracePath: '/artifacts/e.json' }), s('Promote', { candidatePath: '/shadow/a.js', targetPath: '/self/a.js', evidencePath: '/artifacts/e.json' }));
  assert.deepEqual(s('ReadFile', { path: 'opfs:/x.bin', binary: true }), s('ReadFile', { path: 'opfs:/x.bin', mode: 'binary' }));
  assert.deepEqual(s('ReadFile', { path: 'vfs:/a', backend: 'opfs' }), s('ReadFile', { path: '/a' }));
  assert.deepEqual(s('WriteFile', { path: '/shadow/a.json', content: { a: 1 } }), s('WriteFile', { path: '/shadow/a.json', content: '{\n  "a": 1\n}\n', create: true, mode: 'text' }));
  assert.notDeepEqual(s('Head', { path: 'vfs:/core/a.js' }), s('Head', { path: '/core/a.js' }));
  assert.notDeepEqual(s('Grep', { pattern: 'foo  ' }), s('Grep', { pattern: 'foo' }));
  assert.equal(s('EditFile', { path: '/shadow/a', patch: [{ find: 'x', replace: 'y', count: '0' }] }).args.patch[0].count, 1);
  for (const [name, args] of [['AwaitWorkers', {}], ['EditFile', { path: '/shadow/a' }], ['EditFile', { path: '/shadow/a', patch: [{ match: 'x' }] }], ['Git', { command: 'add' }], ['Git', { command: 'push' }], ['Git', { command: 'commit' }],
    ['DopplerOptimize', { action: 'prepare-promotion' }], ['Head', { path: '' }], ['Head', { path: 12 }], ['constructor', {}]]) assert(s(name, args).error, name);
});
test('a faulty key stops the run', () => {
  assert.throws(() => key([{ id: 'a', accept: [] }]), /key a/);
  assert.throws(() => key([{ id: 'a', accept: [[{ name: 'Head', args: {} }]] }]), /missing path/);
});
