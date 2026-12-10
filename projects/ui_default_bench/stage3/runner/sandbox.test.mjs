// What a builder can reach from inside the sandbox, and what stops a run at its spending cap.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { estimateCostUsd, parseCliEvents, prepareClaudeHome, sandboxedForCli } from './adapters.mjs';
import { parseArgs, runAgent, usageCostUsd } from './openai_api_agent.mjs';
import { runSandboxedAgent } from './run.mjs';

function fakeHome(t) {
  const home = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 's3-home-')));
  t.after(() => fs.rmSync(home, { recursive: true, force: true }));
  const write = (rel, text) => {
    const file = path.join(home, rel);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, text);
    return file;
  };
  const login = write('.claude/.credentials.json', '{"claudeAiOauth":{"accessToken":"first"}}');
  write('.claude/settings.json', '{"hooks":{}}');
  write('.claude/history.jsonl', '{"display":"a private prompt"}\n');
  write('.claude/skills/private-skill/SKILL.md', 'private');
  write('.claude.json', JSON.stringify({
    userID: 'u1', hasCompletedOnboarding: true,
    projects: { '/home/someone/private-project': { history: ['private'] } },
    mcpServers: { planted: { command: 'anything' } }, githubRepoPaths: { 'org/private': ['/x'] },
  }));
  return { home, login, write };
}

/** The docker arguments the Linux sandbox would use, built on any platform against a fake home. */
function linuxArgs(home, ownDir, cli, options) {
  const platform = Object.getOwnPropertyDescriptor(process, 'platform');
  const realHome = process.env.HOME;
  Object.defineProperty(process, 'platform', { value: 'linux' });
  process.env.HOME = home;
  try {
    const [command, args] = sandboxedForCli(ownDir, cli, {}, options)('claude', ['--version']);
    assert.equal(command, 'docker');
    return args;
  } finally {
    process.env.HOME = realHome;
    Object.defineProperty(process, 'platform', platform);
  }
}
const mountsOf = (args) => args.flatMap((arg, i) => (args[i - 1] === '-v' ? [arg] : []));

test('the container has its own network and sees none of the host Claude config', (t) => {
  const { home } = fakeHome(t);
  const work = fs.mkdtempSync(path.join(home, 'work-'));
  for (const cli of ['claude', 'agy', 'codex', 'openai-api', 'none']) {
    const args = linuxArgs(home, work, cli);
    assert.ok(args.includes('--network=bridge'), cli);
    assert.equal(args.some((arg) => arg.startsWith('--network=host')), false, cli);
    // No mount exposes the host's ~/.claude or ~/.claude.json, whole or in part.
    assert.deepEqual(mountsOf(args).filter((mount) => mount.startsWith(path.join(home, '.claude'))), [], cli);
  }
  // Without a private home the Claude CLI gets an empty directory, enough for `--version`.
  const bare = linuxArgs(home, work, 'claude');
  assert.equal(bare[bare.indexOf(path.join(home, '.claude')) - 1], '--tmpfs');

  const agentHome = prepareClaudeHome(home);
  t.after(() => agentHome.finish());
  const mounts = mountsOf(linuxArgs(home, work, 'claude', { agentHome }));
  const dirMount = mounts.find((mount) => mount.endsWith(`:${path.join(home, '.claude')}`));
  const stateMount = mounts.find((mount) => mount.endsWith(`:${path.join(home, '.claude.json')}`));
  assert.ok(dirMount && stateMount);
  // The private directory holds the login and nothing else from the host.
  assert.deepEqual(fs.readdirSync(dirMount.split(':')[0]), ['.credentials.json']);
  // The state file is a copy without the host's project list, MCP servers or repository paths.
  assert.deepEqual(JSON.parse(fs.readFileSync(stateMount.split(':')[0], 'utf8')), { userID: 'u1', hasCompletedOnboarding: true });
});

test('a private Claude home keeps the login working and lets nothing else back onto the host', (t) => {
  const refreshed = '{"claudeAiOauth":{"accessToken":"second"}}';
  const start = () => {
    const x = fakeHome(t);
    const agentHome = prepareClaudeHome(x.home);
    return { ...x, agentHome, mine: path.join(agentHome.dir, '.credentials.json'), hostDir: path.join(x.home, '.claude') };
  };
  const hostFiles = (x) => fs.readdirSync(x.hostDir).sort();
  const untouched = ['.credentials.json', 'history.jsonl', 'settings.json', 'skills'];

  // What the CLI or the agent writes beside the login is thrown away.
  let x = start();
  fs.writeFileSync(path.join(x.agentHome.dir, 'settings.json'), '{"hooks":{"planted":true}}');
  fs.writeFileSync(path.join(x.agentHome.dir, 'CLAUDE.md'), 'planted instructions');
  assert.deepEqual(x.agentHome.finish(), { credentials: 'unchanged', linked: true });
  assert.deepEqual(hostFiles(x), untouched);
  assert.equal(fs.readFileSync(path.join(x.hostDir, 'settings.json'), 'utf8'), '{"hooks":{}}');
  assert.equal(fs.existsSync(path.dirname(x.agentHome.dir)), false);
  assert.deepEqual(x.agentHome.finish(), { credentials: 'unchanged', linked: true });

  // A token refresh written in place reaches the host at once, through the hard link.
  x = start();
  fs.writeFileSync(x.mine, refreshed);
  assert.equal(fs.readFileSync(x.login, 'utf8'), refreshed);
  assert.equal(x.agentHome.finish().credentials, 'refreshed-in-place');

  // A refresh that replaced the file is copied to the host, which had not changed meanwhile.
  x = start();
  fs.writeFileSync(`${x.mine}.next`, refreshed);
  fs.renameSync(`${x.mine}.next`, x.mine);
  assert.equal(fs.readFileSync(x.login, 'utf8'), '{"claudeAiOauth":{"accessToken":"first"}}');
  assert.equal(x.agentHome.finish().credentials, 'copied-back');
  assert.equal(fs.readFileSync(x.login, 'utf8'), refreshed);
  assert.equal(fs.statSync(x.login).mode & 0o777, 0o600);
  assert.deepEqual(hostFiles(x), untouched);

  // Both sides refreshed: the host keeps its own and the conflict is reported.
  x = start();
  fs.writeFileSync(`${x.mine}.next`, refreshed);
  fs.renameSync(`${x.mine}.next`, x.mine);
  fs.writeFileSync(`${x.login}.host`, '{"claudeAiOauth":{"accessToken":"host"}}');
  fs.renameSync(`${x.login}.host`, x.login);
  assert.equal(x.agentHome.finish().credentials, 'conflict');
  assert.equal(fs.readFileSync(x.login, 'utf8'), '{"claudeAiOauth":{"accessToken":"host"}}');

  // A login the sandbox deleted, replaced with a link, or replaced with junk never reaches the host.
  for (const damage of [
    (file) => fs.rmSync(file),
    (file) => { fs.rmSync(file); fs.symlinkSync('/etc/hostname', file); },
    (file) => { fs.rmSync(file); fs.writeFileSync(file, 'not a login'); },
  ]) {
    x = start();
    damage(x.mine);
    assert.match(x.agentHome.finish().credentials, /^(removed-in-sandbox|conflict)$/);
    assert.equal(fs.readFileSync(x.login, 'utf8'), '{"claudeAiOauth":{"accessToken":"first"}}');
  }

  // A host that is not logged in gets an empty private home.
  x = fakeHome(t);
  fs.rmSync(x.login);
  const empty = prepareClaudeHome(x.home);
  assert.deepEqual(fs.readdirSync(empty.dir), []);
  assert.equal(empty.finish().credentials, 'none');
});

test('the OpenAI adapter stops itself before the request after its cap is reached', async () => {
  const pricing = { inputPerM: 5, cacheReadPerM: 0.5, cacheWritePerM: 0, outputPerM: 20 };
  const usage = { input_tokens: 100_000, input_tokens_details: { cached_tokens: 20_000 }, output_tokens: 5_000 };
  // 80000*5 + 20000*0.5 + 5000*20 = 510000 / 1e6 = $0.51 a turn.
  const turn = { input_tokens: 100_000, cached_input_tokens: 20_000, cache_write_input_tokens: 0, output_tokens: 5_000 };
  assert.equal(usageCostUsd(turn, pricing), 0.51);
  assert.equal(usageCostUsd(turn, pricing), estimateCostUsd({ uncachedInput: 80_000, cacheRead: 20_000, cacheWrite: 0, output: 5_000 }, pricing));

  const session = async (opts, replies) => {
    const events = [];
    const tools = [];
    let calls = 0;
    const code = await runAgent({ model: 'm', effort: 'medium', maxTurns: 60, prompt: 'p', maxUsd: null, pricing: null, ...opts }, {
      call: async () => replies[calls++] ?? { id: 'done', usage, output: [] },
      emit: (event) => events.push(event),
      tool: (name) => { tools.push(name); return 'ok'; },
    });
    return { code, calls, tools, events, text: events.map((event) => JSON.stringify(event)).join('\n') };
  };
  const wantsTool = (id) => ({ id, usage, output: [{ type: 'function_call', call_id: id, name: 'run_command', arguments: '{}' }] });
  const busy = Array.from({ length: 10 }, (_, i) => wantsTool(`r${i}`));

  // Cap $1.00 at $0.51 a turn: the second reply crosses it, so the third request is never sent
  // and the tool call that reply asked for is not run.
  const capped = await session({ maxUsd: 1, pricing }, busy);
  assert.equal(capped.calls, 2);
  assert.deepEqual(capped.tools, ['run_command']);
  assert.deepEqual(capped.events.map((event) => event.type), ['turn.completed', 'turn.completed', 'budget.stopped']);
  assert.deepEqual(capped.events.at(-1), { type: 'budget.stopped', spentUsd: 1.02, capUsd: 1 });
  assert.equal(capped.code, 1);
  const parsed = parseCliEvents('openai-api', capped.text, pricing);
  assert.deepEqual([parsed.ended, parsed.turns, parsed.costUsd], ['budget-stopped', 2, 1.02]);

  // Under the cap the run finishes on its own; without a cap nothing changes.
  const finished = await session({ maxUsd: 5, pricing }, [wantsTool('a'), wantsTool('b')]);
  assert.deepEqual([finished.code, finished.calls, finished.events.at(-1).type], [0, 3, 'turn.completed']);
  const uncapped = await session({}, busy.slice(0, 4));
  assert.deepEqual([uncapped.code, uncapped.calls], [0, 5]);

  // A cap the adapter cannot meter is refused before any request.
  for (const bad of [{ maxUsd: 1, pricing: null }, { maxUsd: 1, pricing: 'invalid' }, { maxUsd: 0, pricing }, { maxUsd: Number.NaN, pricing }]) {
    const refused = await session(bad, busy);
    assert.deepEqual([refused.code, refused.calls, refused.events[0].type], [1, 0, 'turn.failed']);
  }
  assert.deepEqual(parseArgs(['--max-usd', '0.9', '--pricing', JSON.stringify(pricing)]).pricing, pricing);
  assert.equal(parseArgs(['--pricing', '{broken']).pricing, 'invalid');
});

test('the runner ends a CLI that reports usage as it goes once the spend reaches the cap', async (t) => {
  const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 's3-meter-')));
  const saved = { PATH: process.env.PATH, NO_SANDBOX: process.env.STAGE3_TEST_NO_SANDBOX };
  process.env.PATH = `${tmp}:${saved.PATH}`;
  process.env.STAGE3_TEST_NO_SANDBOX = '1';
  t.after(() => {
    process.env.PATH = saved.PATH;
    if (saved.NO_SANDBOX === undefined) delete process.env.STAGE3_TEST_NO_SANDBOX;
    else process.env.STAGE3_TEST_NO_SANDBOX = saved.NO_SANDBOX;
    fs.rmSync(tmp, { recursive: true, force: true });
  });
  // Each fake reports $0.01 of usage every 30 ms and would go on for a minute.
  const fake = (name, event) => {
    fs.writeFileSync(path.join(tmp, name), [
      `#!${process.execPath}`,
      'let n = 0;',
      'const timer = setInterval(() => {',
      `  console.log(JSON.stringify(${event}));`,
      "  require('node:fs').appendFileSync(process.cwd() + '/steps.log', 'x');",
      '  if (++n >= 2000) clearInterval(timer);',
      '}, 30);',
    ].join('\n'), { mode: 0o755 });
  };
  fake('agy', "{ event: 'step_update', step_update: { step_index: n, usage: { input_tokens: 1000, cache_read_tokens: 0, output_tokens: 0 } } }");
  fake('codex', "{ type: 'turn.completed', usage: { input_tokens: 1000, cached_input_tokens: 0, output_tokens: 0 } }");
  const pricing = { inputPerM: 10, cacheReadPerM: 1, cacheWritePerM: 0, outputPerM: 30 };

  for (const cli of ['agy', 'codex']) {
    const cwd = fs.mkdtempSync(path.join(tmp, `${cli}-`));
    const result = await runSandboxedAgent({ cli, model: 'm', effort: 'medium' }, 'p', { cwd, capUsd: 0.05, timeoutMinutes: 1, pricing });
    assert.equal(result.ended, 'budget-stopped', cli);
    assert.equal(result.timedOut, false, cli);
    assert.ok(result.spendAtStopUsd >= 0.05 && result.spendAtStopUsd < 0.2, `${cli} stopped at ${result.spendAtStopUsd}`);
    assert.ok(result.wallSeconds < 20, cli);
    // The process is gone: no further step is logged.
    const steps = fs.readFileSync(path.join(cwd, 'steps.log'), 'utf8').length;
    await new Promise((resolve) => setTimeout(resolve, 200));
    assert.equal(fs.readFileSync(path.join(cwd, 'steps.log'), 'utf8').length, steps, cli);
    // Turns already reported are priced; a CLI ended before its final total leaves the cost unknown.
    if (cli === 'codex') assert.ok(result.costUsd >= 0.05, cli);
    else assert.equal(result.costUsd, null, cli);
  }

  // Without a cap, or under it, the same CLI is left alone until the time limit.
  const cwd = fs.mkdtempSync(path.join(tmp, 'free-'));
  const free = await runSandboxedAgent({ cli: 'codex', model: 'm', effort: 'medium' }, 'p', { cwd, capUsd: null, timeoutMinutes: 0.01, pricing });
  assert.equal(free.timedOut, true);
  assert.equal(free.spendAtStopUsd, undefined);
});
