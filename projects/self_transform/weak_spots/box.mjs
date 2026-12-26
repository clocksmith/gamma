// Runs code that a model wrote, on macOS: no network, no other program started, no writing outside a fresh folder, and nothing of the owner's folders, drives or temporary files readable but the tools.
import { spawn } from 'child_process';
import { mkdtempSync, mkdirSync, readdirSync, realpathSync, rmSync, writeFileSync } from 'fs';
import { homedir, tmpdir } from 'os';
import { dirname, join, resolve } from 'path';

const home = homedir(), tsc = process.env.TSC ?? join(home, 'deco/doppler/node_modules/typescript');
const node = realpathSync(process.execPath), readable = [dirname(dirname(node)), join(home, '.cargo/bin'), join(home, '.rustup'), realpathSync(tsc)];
if (readable.some(x => (home + '/').startsWith(x + '/'))) throw Error('a tool lies directly in the home folder, so the box would open all of it');
const profile = (dir, fork, command) => `(version 1)(allow default)(deny network*)(deny file-write*)(allow file-write* (subpath "${dir}") (literal "/dev/null"))
(deny file-read* ${['/Users', '/Volumes', '/private/tmp', '/private/var/folders', '/private/var/tmp', '/private/var/root'].map(x => `(subpath "${x}")`).join(' ')})(allow file-read* (subpath "${dir}") ${readable.map(x => `(subpath "${x}")`).join(' ')})(allow file-read-metadata)${fork ? '' : `(deny process-fork)(deny process-exec*)(allow process-exec* (literal "${command}"))`}`;

function start(dir, command, args, { stdin = '', ms = 5000, fork = false }) {
  return new Promise(done => {
    const child = spawn('/usr/bin/sandbox-exec', ['-p', profile(dir, fork, command), command, ...args], { cwd: dir, detached: true, env: { PATH: [...new Set([dirname(process.execPath), join(home, '.cargo/bin'), '/usr/bin', '/bin', '/opt/homebrew/bin'])].join(':'), HOME: dir, TMPDIR: dir, LC_ALL: 'en_US.UTF-8', RUSTUP_HOME: join(home, '.rustup'), CARGO_HOME: join(home, '.cargo') } });
    let out = '', err = '', late = false;
    const stop = () => { late = true; try { process.kill(-child.pid, 'SIGKILL'); } catch { /* it has ended */ } }, timer = setTimeout(stop, ms);
    child.stdout.on('data', x => { out += x; if (out.length > 1e6) stop(); }); child.stderr.on('data', x => { if (err.length < 1e5) err += x; });
    child.stdin.on('error', () => {}); child.stdin.end(stdin);
    child.on('error', e => { clearTimeout(timer); done({ code: -1, out, err: String(e), late }); });
    child.on('close', code => { clearTimeout(timer); done({ code: code ?? -1, out, err, late }); });
  });
}
// A box is one fresh folder. `files` are written into it, then commands run there, one after the other.
export async function box(files, work) {
  const dir = realpathSync(mkdtempSync(join(tmpdir(), 'weak-spots-')));
  try {
    for (const [name, text] of Object.entries(files)) { const at = resolve(dir, name); if (!at.startsWith(dir + '/')) throw Error('a file outside the box'); mkdirSync(dirname(at), { recursive: true }); writeFileSync(at, text); }
    const run = (command, args = [], how = {}) => start(dir, command, args, how);
    return await work({
      dir, run,
      write: (name, text) => { const at = resolve(dir, name); if (!at.startsWith(dir + '/')) throw Error('a file outside the box'); writeFileSync(at, text); },
      files: () => readdirSync(dir, { recursive: true, withFileTypes: true }).filter(x => !x.isDirectory()).map(x => join(x.parentPath, x.name).slice(dir.length + 1)).sort(),
      jq: (program, input, args = []) => run('/usr/bin/jq', [...args, program], { stdin: input }),
      awk: (program, input, args = []) => run('/usr/bin/awk', [...args, program], { stdin: input }),
      node: (file, stdin) => run(node, ['--max-old-space-size=256', file], { stdin }),
      types: file => run(node, [join(realpathSync(tsc), 'bin/tsc'), '--noEmit', '--strict', '--target', 'es2022', file], { ms: 30000 }),
      // `text` is a whole Rust program. It is compiled and run once for each input.
      rust: async (text, inputs = ['']) => {
        writeFileSync(join(dir, 'main.rs'), text);
        const made = await run('rustc', ['--edition', '2021', '-O', '-o', 'main', 'main.rs'], { ms: 60000, fork: true });
        return { made, runs: made.code ? [] : await inputs.reduce(async (list, stdin) => [...await list, await run(join(dir, 'main'), [], { stdin })], Promise.resolve([])) };
      },
    });
  } finally { rmSync(dir, { recursive: true, force: true }); }
}
// The last fenced block of a reply, or else the whole reply.
export const code = reply => { const b = [...(reply + '\n').matchAll(/^[ \t]*```[^\n`]*\n([\s\S]*?)(?:^[ \t]*```|(?![\s\S]))/gm)].map(m => m[1]); return (b.at(-1) ?? reply).replace(/\n$/, ''); };
