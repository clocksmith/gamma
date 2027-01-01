import test from 'node:test';
import assert from 'node:assert/strict';
import {encode,decode} from './documents.mjs';

test('preserve byte identity across eol changes, front matter, tables and code', () => {
  const text = '---\nname: train\r\n---\n##  Title\r- [x] ready\n| key | val |\n|:---|---:|\n| x | y\\|z |\n~~~js\n# code\n~~~\nλ';
  const jsonl = encode(Buffer.from(text));
  const records = jsonl.trim().split('\n').map(JSON.parse);
  assert.deepEqual(records.map(x => x.type), ['document','startMetadata','metadata','endMetadata',
    'heading','item','columns','alignment','row','startCode','code','endCode','text']);
  assert.equal(records[2].value,'train');
  assert.deepEqual(records[8].cells,[' x ',' y\\|z ']);
  assert.equal(decode(jsonl).toString(), text);
  for (const s of ['','\n','\ufefftext\n\n','\r\nX\n','empty: '])
    assert.deepEqual(decode(encode(Buffer.from(s))), Buffer.from(s));
});

test('reject corruption, hidden data and invalid bytes', () => {
  const data = encode(Buffer.from('test'));
  assert.throws(() => decode(data.replace('test','lost')), /checksum/);
  assert.throws(() => decode(data.replace('"text":"test"', '"text":"test","ignored":1')), /canonical/);
  assert.throws(() => encode(Buffer.from([255])), /UTF-8/);
});

test('alias records store only their target', () => {
  const data = encode(Buffer.from('AGENTS.md'), true);
  assert.equal(JSON.parse(data.split('\n')[1]).target,'AGENTS.md');
  assert.equal(decode(data).toString(),'AGENTS.md');
});

test('headings and tables inside both kinds of fenced code remain code', () => {
  for (const fence of ['```','~~~']) {
    const bytes = Buffer.from(fence+'js\n# heading\n| A |\n|---|\n'+fence+'\n');
    const data = encode(bytes);
    const types = data.trim().split('\n').map(line=>JSON.parse(line).type);
    assert.deepEqual(types, ['document','startCode','code','code','code','endCode']);
    assert.deepEqual(decode(data),bytes);
  }
});

import {execFileSync} from 'node:child_process';
import {mkdtempSync,mkdirSync,copyFileSync,readFileSync,existsSync,readlinkSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {readDocument} from './documents.mjs';

test('old readers see original bytes and aliases only in an external index export', t => {
  const parent = mkdtempSync(join(tmpdir(),'gamma-view-'));
  t.after(()=>rmSync(parent,{recursive:true,force:true}));
  const cwd = join(parent,'checkout'), view = join(parent,'outside');
  execFileSync('git',['init','-q',cwd]);
  const tools = join(cwd,'tools');
  mkdirSync(tools);
  for (const file of ['documents.mjs','document-view.mjs'])
    copyFileSync(join(import.meta.dirname,file),join(tools,file));
  const data = Buffer.from('# Frozen\r\n\r\nExact text.');
  const file = join(cwd,'PLAN.doc.jsonl');
  writeFileSync(file,encode(data));
  writeFileSync(join(cwd,'CLAUDE.doc.jsonl'),encode(Buffer.from('AGENTS.md'),true));
  writeFileSync(join(cwd,'AGENTS.md'),'[Plan](PLAN.doc.jsonl)\n');
  execFileSync('git',['add','.'],{cwd});
  assert.deepEqual(readDocument(join(cwd,'PLAN.md')),data);
  const exportView = target => execFileSync(process.execPath,['tools/document-view.mjs','view',target],{cwd,stdio:'pipe'});
  assert.throws(()=>exportView(join(cwd,'unsafe')));
  exportView(view);
  assert.throws(()=>exportView(view));
  assert.equal(readlinkSync(join(view,'CLAUDE.md')),'AGENTS.md');
  assert.equal(readFileSync(join(view,'AGENTS.md'),'utf8'),'[Plan](PLAN.md)\n');
  assert.deepEqual(readFileSync(join(view,'PLAN.md')),data);
  assert.equal(existsSync(join(cwd,'PLAN.md')),false);
  assert.equal(existsSync(file),true);
  const verify = () => execFileSync(process.execPath,['tools/document-view.mjs','check'],{cwd,stdio:'pipe'});
  rmSync(file);
  assert.throws(verify);
  execFileSync('git',['update-index','--skip-worktree','PLAN.doc.jsonl'],{cwd});
  assert.match(verify().toString(),/Verified 2/);
});
