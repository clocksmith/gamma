import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

// A scored worker needs a baseline for its own diff, not the earlier Git
// object store. In particular, a diagnosis worker must not inherit the
// clean pre-fault commit. Retain the worktree exactly, including tracked
// files whose names happen to match an ignore rule.
export function startWorkerHistory(dir) {
  const root = fs.realpathSync(dir);
  const metadata = path.join(root, '.git');
  if (!fs.lstatSync(metadata).isDirectory()) {
    throw new Error('Expected an owned standalone worker repository');
  }
  const env = Object.fromEntries(Object.entries(process.env).filter(([key]) => !key.startsWith('GIT_')));
  env.GIT_CONFIG_NOSYSTEM = '1';
  env.GIT_CONFIG_GLOBAL = '/dev/null';
  env.GIT_LITERAL_PATHSPECS = '1';
  const git = (args, input) => {
    const out = spawnSync('git', args, { cwd: root, env, input, maxBuffer: 32 * 1024 * 1024 });
    if (out.status !== 0) throw new Error('Could not prepare a clean worker repository');
    return out.stdout;
  };
  if (git(['rev-parse', '--show-toplevel']).toString().trim() !== root) {
    throw new Error('Worker repository root mismatch');
  }
  const bytes = git(['ls-files', '--stage', '-z']);
  const decoded = bytes.toString('utf8');
  if (!Buffer.from(decoded).equals(bytes)) throw new Error('Worker paths must be valid UTF-8');
  const index = decoded.split('\0').filter(Boolean);
  const kept = [];
  for (const row of index) {
    const match = /^([0-9]+) [0-9a-f]+ 0\t([\s\S]+)$/.exec(row);
    if (!match || match[1] === '160000') {
      throw new Error('Scored worker input cannot contain submodules or unresolved index entries');
    }
    const file = path.resolve(root, match[2]);
    if (!file.startsWith(root + path.sep)) throw new Error('Worker source escapes its own directory');
    // A planned edit can delete a tracked path. Never reintroduce it.
    try { fs.lstatSync(file); kept.push(match[2]); } catch (error) {
      if (error.code !== 'ENOENT' && error.code !== 'ENOTDIR') throw error;
    }
  }

  fs.rmSync(metadata, { recursive: true, force: false });
  git(['init', '-q', '--template=']);
  if (kept.length) git(['add', '-f', '--pathspec-from-file=-', '--pathspec-file-nul'],
    Buffer.from(kept.join('\0') + '\0'));
}
