#!/usr/bin/env node
// Reconstruct an external, disposable view for pinned readers. Never materialize
// Markdown over a checkout. Only tracked paths, never document values, select files.
import {execFileSync} from 'node:child_process';
import {existsSync, mkdirSync, readFileSync, realpathSync, symlinkSync, unlinkSync, writeFileSync} from 'node:fs';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {decode} from './documents.mjs';

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const git = (...args) => execFileSync('git', args, {cwd:root,encoding:'utf8',maxBuffer:64<<20});
const inside = (folder, file) => file === folder || file.startsWith(folder + path.sep);
const record = file => file.replace(/\.md$/,'.doc.jsonl');
const legacy = file => file.replace(/\.doc\.jsonl$/,'.md');

function external(destination) {
  const absolute = path.resolve(destination);
  const folder = path.join(realpathSync(path.dirname(absolute)),path.basename(absolute));
  for (let parent = path.dirname(folder); ; parent = path.dirname(parent)) {
    if (parent === root || existsSync(path.join(parent,'.git')))
      throw Error('Choose a fresh directory outside any checkout');
    if (path.dirname(parent) === parent) break;
  }
  mkdirSync(folder, {mode:0o700});
  return folder;
}

function restore(dir, file) {
  const input = path.join(dir,file);
  const output = legacy(input);
  const source = readFileSync(input,'utf8');
  const bytes = decode(source);
  const first = source.split('\n',2)[1];
  if (first && JSON.parse(first).type === 'alias') {
    const target = bytes.toString('utf8');
    if (path.isAbsolute(target) || !inside(dir,path.resolve(path.dirname(output),target)))
      throw Error('Unexpected alias outside the view: '+file);
    symlinkSync(target, output);
  } else {
    writeFileSync(output,bytes,{flag:'wx'});
  }
  unlinkSync(input);
}

function generate(destination, loaders) {
  const dir = external(destination);
  const args = ['checkout-index','--prefix='+dir+path.sep];
  if (loaders) {
    const files = git('ls-files','-z','--','skills','projects/enwiki9/skills','.claude/commands',
      '.agents/skills','.codex/skills','.claude/skills','.gemini/skills','projects/enwiki9/.*/skills',
      'AGENTS.md','CLAUDE.doc.jsonl','GEMINI.doc.jsonl').split('\0').filter(Boolean);
    git(...args,'--ignore-skip-worktree-bits','--',...files);
    for (const name of files.filter(f => f.includes('/scripts/'))) {
      // Keep project-relative imports in the skill's own helper intact.
      const output = path.join(dir,name);
      unlinkSync(output);
      symlinkSync(path.join(root,name),output);
    }
  } else {
    // Use the index so an untracked study, credential or local output never enters the view.
    git(...args,'--all');
  }
  const files = git('ls-files','-z','--','*.doc.jsonl','*README.md','*AGENTS.md').split('\0').filter(Boolean);
  for (const file of files) {
    const target = path.join(dir,file);
    if (!existsSync(target)) continue; // sparse checkout
    if (file.endsWith('.doc.jsonl')) {
      restore(dir,file);
    } else if (!loaders && ['README.md','AGENTS.md'].includes(path.basename(file))) {
      // Reverse only the navigation edits made to live guides.
      const source = readFileSync(target,'utf8');
      const original = source.replace(/\n<!-- gamma-documents:start -->[\s\S]*?<!-- gamma-documents:end -->\n/, '')
        .replaceAll('.doc.jsonl','.md');
      if (source !== original) writeFileSync(target,original);
    }
  }
  if (loaders) {
    for (const file of files.filter(f => f.endsWith('/SKILL.doc.jsonl') || f === 'AGENTS.md')) {
      const output = path.join(dir,legacy(file));
      if (!existsSync(output)) continue;
      const linked = readFileSync(output,'utf8').replace(/\]\(([^#):\s]+)(#[^)]*)?\)/g,
        (link,ref,fragment) => {
          const local = path.resolve(root,path.dirname(file),ref);
          if (!inside(root,local)) return link;
          const source = existsSync(local) ? local : record(local);
          if (!existsSync(source)) throw Error('Missing skill reference '+ref);
          return ']('+pathToFileURL(source).href+(fragment || '')+')';
        });
      writeFileSync(output,linked);
    }
  }
  console.log(dir);
}

const [command,target] = process.argv.slice(2);
if (command === 'check' && !target) {
  let count = 0;
  for (const entry of git('ls-files','-t','-z','--','*.doc.jsonl').split('\0').filter(Boolean)) {
    const file = entry.slice(2);
    // Sparse checkouts intentionally omit archived trees. Verify those blobs
    // from the index without masking a missing file in the active checkout.
    try {
      const source = entry.startsWith('S ') ? git('cat-file','blob',':'+file) : readFileSync(path.join(root,file),'utf8');
      decode(source);
    } catch (error) { throw Error(file+': '+error.message); }
    count++;
  }
  console.log('Verified '+count+' document records.');
} else if (target && ['loaders','view'].includes(command)) {
  generate(target,command==='loaders');
} else {
  throw Error('Usage: node tools/document-view.mjs check | view NEW_DIRECTORY | loaders NEW_DIRECTORY');
}
