import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { describe, it } from 'node:test';
import { fileURLToPath } from 'node:url';
import { sandboxFingerprint } from './adapters.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const LAUNCH_PILOT = path.join(HERE, 'launch-pilot.sh');
const RUN_MJS = path.join(HERE, 'run.mjs');

function initStarterRepo(dir, files) {
  fs.mkdirSync(dir, { recursive: true });
  for (const [rel, content] of Object.entries(files)) {
    const abs = path.join(dir, rel);
    fs.mkdirSync(path.dirname(abs), { recursive: true });
    fs.writeFileSync(abs, content);
  }
  const git = (...args) => {
    const r = spawnSync('git', args, { cwd: dir, encoding: 'utf8' });
    if (r.status !== 0) throw new Error(`git ${args.join(' ')} failed: ${r.stderr}`);
    return r.stdout.trim();
  };
  git('init', '-q');
  git('config', 'user.email', 'test@local');
  git('config', 'user.name', 'Test');
  git('add', '-A');
  git('commit', '-q', '-m', 'init');
  return git('rev-parse', 'HEAD');
}

describe('Stage 3 launch-pilot.sh end-to-end load-refusal resume test', () => {
  it('runs a full matched v2/r2 pair with fake CLI, forces load refusal after v2 release, resumes at change1, and preserves original release charge', () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 's3-launcher-e2e-'));
    try {
      const stateDir = path.join(tmp, 'state');
      const sealedDir = path.join(stateDir, 'pilot-sealed');
      const binDir = path.join(tmp, 'bin');
      const callLog = path.join(tmp, 'cli-calls.jsonl');
      const loadFile = path.join(tmp, 'load.txt');

      fs.mkdirSync(path.join(sealedDir, 'changes'), { recursive: true });
      fs.mkdirSync(path.join(sealedDir, 'checks', 'demo'), { recursive: true });
      fs.mkdirSync(path.join(stateDir, 'probes'), { recursive: true });
      fs.mkdirSync(binDir, { recursive: true });

      // Minimal brief, simulator, and sealed changes.
      const briefPath = path.join(tmp, 'brief.md');
      const simPath = path.join(tmp, 'demo-service.js');
      fs.writeFileSync(briefPath, '# Demo brief\n<!-- delivery: filled in per starter from stage1.json -->\n');
      fs.writeFileSync(simPath, 'export const sim = 1;\n');
      fs.writeFileSync(path.join(sealedDir, 'changes', 'demo-change-1.md'), '# Change 1\n');
      fs.writeFileSync(path.join(sealedDir, 'changes', 'demo-change-2.md'), '# Change 2\n');

      // Fake hidden check script: writes a passing gate array to --out.
      const checkScript = path.join(sealedDir, 'checks', 'demo', 'check.mjs');
      fs.writeFileSync(
        checkScript,
        `import fs from 'node:fs';
const args = process.argv.slice(2);
const out = args[args.indexOf('--out') + 1];
const stage = args[args.indexOf('--stage') + 1];
fs.writeFileSync(out, JSON.stringify({ stage, gate: [{ id: stage + '-ok', pass: true }] }));
`,
      );

      // Two disposable starter repos (v2 static, r2 built-to-dist).
      const v2Dir = path.join(tmp, 'starter-v2');
      const r2Dir = path.join(tmp, 'starter-r2');
      const v2Commit = initStarterRepo(v2Dir, {
        'example/index.html': '<!doctype html><html><body><div id="app">v2</div></body></html>\n',
        'example/src/main.mjs': 'console.log("v2");\n',
      });
      const r2Commit = initStarterRepo(r2Dir, {
        'example/dist/web/index.html': '<!doctype html><html><body><div id="app">r2</div></body></html>\n',
        'example/src/main.tsx': 'console.log("r2");\n',
      });

      // Passing probe receipt for our fake opus agent.
      fs.writeFileSync(
        path.join(stateDir, 'probes', 'opus.json'),
        JSON.stringify({
          agentId: 'opus',
          provider: 'anthropic',
          cli: 'claude',
          model: 'claude-opus-5-5',
          effort: 'medium',
          sandbox: sandboxFingerprint(),
          isolated: true,
          ok: true,
        }),
      );

      // Fake `claude` CLI on PATH: records every invocation, mutates a source file,
      // and emits a deterministic stream-json result with fixed cost per link.
      const fakeClaude = path.join(binDir, 'claude');
      fs.writeFileSync(
        fakeClaude,
        `#!${process.execPath}
import fs from 'node:fs';
import path from 'node:path';
const cwd = process.cwd();
const link = path.basename(cwd).replace(/^repo-/, '');
const costs = { release: 0.42, change1: 0.21, change2: 0.19 };
const cost = costs[link] ?? 0.1;
fs.appendFileSync(${JSON.stringify(callLog)}, JSON.stringify({ cwd, link, cost }) + '\\n');
fs.mkdirSync(path.join(cwd, 'example/src'), { recursive: true });
fs.appendFileSync(path.join(cwd, 'example/src/work.txt'), link + '\\n');
console.log(JSON.stringify({
  type: 'result',
  subtype: 'success',
  num_turns: 2,
  total_cost_usd: cost,
  usage: { input_tokens: 100, cache_read_input_tokens: 0, cache_creation_input_tokens: 0, output_tokens: 20 },
}));
`,
        { mode: 0o755 },
      );

      // Pilot config with 3 links and matched v2/r2 pair.
      const cfgPath = path.join(tmp, 'stage3.test.json');
      fs.writeFileSync(
        cfgPath,
        JSON.stringify({
          schema: 'gamma.ui-default-bench.stage3/v1',
          mode: 'calibration-pilot-test',
          task: {
            id: 'demo-task',
            app: 'demo',
            briefPath,
            simPath,
            simDir: 'example/src/services',
            simFile: 'demo-service.js',
            sealedSubdir: 'pilot-sealed',
          },
          arms: {
            v2: { line: 'vanilla', delivery: 'static', localPath: v2Dir, commit: v2Commit },
            r2: { line: 'react', delivery: 'built', localPath: r2Dir, commit: r2Commit },
          },
          deliveries: {
            static: { steps: [], serveRoot: '.', openPath: '/example/', brief: ['- static'] },
            built: { steps: [], serveRoot: 'example/dist/web', openPath: '/', brief: ['- built'] },
          },
          agents: {
            opus: {
              provider: 'anthropic',
              cli: 'claude',
              model: 'claude-opus-5-5',
              effort: 'medium',
              pricing: { inputPerM: 15, cacheReadPerM: 1.5, cacheWritePerM: 18.75, outputPerM: 75 },
            },
          },
          chainsPerArmPerAgent: 1,
          links: ['release', 'change1', 'change2'],
          providerCapsUsd: { anthropic: 50 },
          assignmentCapsUsd: { release: 8, change1: 4, change2: 4 },
          limits: { buildMinutes: 2, changeMinutes: 2, maxLoadPerCoreAtLaunch: 1.0, maxLoadPerCoreAtMeasure: 0.5 },
        }),
      );

      // Load sequence:
      //   1. v2 release -> 0.1 (runs & settles at $0.42)
      //   2. v2 change1 -> 9.5 (LOAD REFUSAL, exit 3!)
      //   3. launch-pilot.sh retries v2 chain -> skips release, change1 sees 0.1 -> runs!
      //   4..7. v2 change2 + r2 release/change1/change2 -> 0.1
      fs.writeFileSync(loadFile, '0.1\n9.5\n0.1\n0.1\n0.1\n0.1\n0.1\n');

      const env = {
        ...process.env,
        PATH: `${binDir}:${process.env.PATH}`,
        STAGE3_STATE: stateDir,
        STAGE3_CONFIG: cfgPath,
        STAGE3_RETRY_SLEEP_SECONDS: '0',
        STAGE3_TEST_NO_SANDBOX: '1',
        STAGE3_TEST_LOAD_FILE: loadFile,
      };

      const launched = spawnSync('bash', [LAUNCH_PILOT, 'opus'], { env, encoding: 'utf8', timeout: 60_000 });
      assert.equal(launched.status, 0, `launch-pilot.sh failed:\n${launched.stdout}\n${launched.stderr}`);

      // Verify load refusal actually happened on v2!
      const v2Log = fs.readFileSync(path.join(stateDir, 'logs', 'chain-opus-v2-1.log'), 'utf8');
      assert.match(v2Log, /Machine too busy to launch: load per core 9\.50/);

      // Verify fake CLI was called exactly 6 times total (never double-ran v2 release!).
      const calls = fs
        .readFileSync(callLog, 'utf8')
        .trim()
        .split('\n')
        .map((l) => JSON.parse(l));
      const v2Calls = calls.filter((c) => c.cwd.includes('demo-opus-v2-1')).map((c) => c.link);
      const r2Calls = calls.filter((c) => c.cwd.includes('demo-opus-r2-1')).map((c) => c.link);
      assert.deepEqual(v2Calls, ['release', 'change1', 'change2']);
      assert.deepEqual(r2Calls, ['release', 'change1', 'change2']);

      // Verify original v2 release ledger charge ($0.42) stayed intact.
      const v2ReleaseLedger = JSON.parse(
        fs.readFileSync(path.join(stateDir, 'runs', 'demo-opus-v2-1', 'release.ledger.json'), 'utf8'),
      );
      assert.equal(v2ReleaseLedger.costUsd, 0.42);
      assert.equal(v2ReleaseLedger.state, 'done');

      // Verify both chains completed and report shows exact total spend = 2 * (0.42 + 0.21 + 0.19) = $1.64.
      const repRes = spawnSync(process.execPath, [RUN_MJS, 'report'], { env, encoding: 'utf8' });
      assert.equal(repRes.status, 0, repRes.stderr);
      const report = JSON.parse(repRes.stdout);
      assert.equal(report.providers.anthropic.meteredUsd, 1.64);
      assert.equal(report.providers.anthropic.unreconciled.length, 0);
      assert.equal(report.perAgentArm['opus:v2'].completed, 1);
      assert.equal(report.perAgentArm['opus:v2'].totalSpendUsd, 0.82);
      assert.equal(report.perAgentArm['opus:r2'].completed, 1);
      assert.equal(report.perAgentArm['opus:r2'].totalSpendUsd, 0.82);
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });
});
