// Multi-CLI adapters and sandbox wrappers for Stage 3 (claude, agy, codex).
// Every CLI runs inside the same filesystem-isolated container on Linux so no
// builder can read ~/deco, ~/.local/state/deco, or host conversation transcripts.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ADAPTER_DIR = path.dirname(fileURLToPath(import.meta.url));
const OPENAI_AGENT_HOST = path.join(ADAPTER_DIR, 'openai_api_agent.mjs');
const OPENAI_AGENT_CONTAINER = '/opt/stage3/openai_api_agent.mjs';

export function resolvePath(p) {
  return typeof p === 'string' && p.startsWith('~/') ? path.join(os.homedir(), p.slice(2)) : p;
}

/**
 * Wraps a command for sandboxed execution inside `ownDir`.
 * On Linux, uses Docker with read-only host tool mounts and isolated tmpfs
 * overlays over host agent session/transcript directories.
 */
export function sandboxedForCli(ownDir, cli = 'claude', extraEnv = {}) {
  const home = os.homedir();
  const real = fs.realpathSync(ownDir);

  if (process.platform === 'linux') {
    const info = os.userInfo();
    const image = process.env.STAGE3_DOCKER_IMAGE || 'ubuntu:24.04';
    const baseRoMounts = [
      '/usr',
      '/lib',
      '/lib64',
      '/etc/ssl',
      '/etc/ca-certificates',
      '/etc/passwd',
      '/etc/group',
      path.join(home, '.local/bin'),
      path.join(home, '.nvm'),
      path.join(home, '.cache/ms-playwright'),
      path.join(home, '.gitconfig'),
    ];
    const dockerArgs = [
      'run', '--rm', '--network=host', '--shm-size=1g',
      '--user', `${info.uid}:${info.gid}`,
      '-e', `HOME=${home}`,
      '-e', `PATH=${path.join(home, '.local/bin')}:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin`,
      '-e', 'CI=1',
      '-w', real,
    ];
    for (const [k, v] of Object.entries(extraEnv)) {
      if (v !== undefined && v !== null) dockerArgs.push('-e', `${k}=${v}`);
    }
    for (const src of baseRoMounts) {
      if (fs.existsSync(src)) dockerArgs.push('-v', `${src}:${src}:ro`);
    }

    if (cli === 'claude') {
      const shareClaude = path.join(home, '.local/share/claude');
      const claudeJson = path.join(home, '.claude.json');
      const claudeDir = path.join(home, '.claude');
      if (fs.existsSync(shareClaude)) dockerArgs.push('-v', `${shareClaude}:${shareClaude}:ro`);
      if (fs.existsSync(claudeJson)) dockerArgs.push('-v', `${claudeJson}:${claudeJson}`);
      if (fs.existsSync(claudeDir)) dockerArgs.push('-v', `${claudeDir}:${claudeDir}`);
      dockerArgs.push(
        '--tmpfs', path.join(home, '.claude/projects'),
        '--tmpfs', path.join(home, '.claude/file-history'),
      );
    } else if (cli === 'codex') {
      const codexDir = path.join(home, '.codex');
      dockerArgs.push('--tmpfs', codexDir);
      for (const rel of ['packages', 'auth.json', 'config.toml']) {
        const p = path.join(codexDir, rel);
        if (fs.existsSync(p)) dockerArgs.push('-v', `${p}:${p}:ro`);
      }
    } else if (cli === 'agy') {
      const geminiDir = path.join(home, '.gemini');
      const agyDir = path.join(geminiDir, 'antigravity-cli');
      dockerArgs.push('--tmpfs', geminiDir, '--tmpfs', agyDir);
      for (const rel of ['antigravity-oauth-token', 'builtin', 'settings.json']) {
        const p = path.join(agyDir, rel);
        if (fs.existsSync(p)) dockerArgs.push('-v', `${p}:${p}:ro`);
      }
    } else if (cli === 'openai-api') {
      dockerArgs.push('-v', `${OPENAI_AGENT_HOST}:${OPENAI_AGENT_CONTAINER}:ro`);
      if (process.env.OPENAI_API_KEY) dockerArgs.push('-e', 'OPENAI_API_KEY');
    } else if (cli !== 'none') {
      throw new Error(`Unknown CLI for sandbox: ${cli}`);
    }

    dockerArgs.push(
      '--tmpfs', path.join(home, '.npm'),
      '-v', `${real}:${real}`,
      image,
    );
    return (command, args) => ['docker', [...dockerArgs, command, ...args]];
  }

  // macOS sandbox-exec fallback.
  const slug = real.replace(/[^a-zA-Z0-9]/g, '-');
  const taskRoot = `/private/tmp/claude-${os.userInfo().uid}`;
  const denied = [
    path.join(home, '.local/state/deco'),
    path.join(home, 'deco'),
    path.join(home, '.claude/projects'),
    path.join(home, '.claude/file-history'),
    path.join(home, '.codex/sessions'),
    path.join(home, '.gemini/antigravity-cli/brain'),
    taskRoot,
  ];
  const allowed = [real, path.join(home, '.claude/projects', slug), path.join(taskRoot, slug)];
  const ancestors = [];
  for (const leaf of allowed) {
    for (let dir = path.dirname(leaf); dir !== path.dirname(dir); dir = path.dirname(dir)) {
      if (!ancestors.includes(dir)) ancestors.push(dir);
    }
  }
  const q = (v) => JSON.stringify(v);
  const profile = [
    '(version 1)',
    '(allow default)',
    `(deny file-read* file-write* ${denied.map((d) => `(subpath ${q(d)})`).join(' ')})`,
    `(allow file-read* ${ancestors.map((d) => `(literal ${q(d)})`).join(' ')})`,
    `(allow file-read* file-write* ${allowed.map((d) => `(subpath ${q(d)})`).join(' ')})`,
  ].join('\n');
  return (command, args) => ['sandbox-exec', ['-p', profile, command, ...args]];
}

/**
 * Builds the headless CLI invocation for a pinned agent configuration.
 */
export function buildCliInvocation(agent, prompt, { cwd, capUsd, timeoutMinutes = 20 } = {}) {
  const { cli, model, effort = 'medium' } = agent;
  if (cli === 'claude') {
    const args = [
      '--print', prompt,
      '--model', model,
      '--effort', effort,
      '--output-format', 'stream-json',
      '--verbose',
      '--dangerously-skip-permissions',
      '--setting-sources', 'project',
      '--strict-mcp-config',
      '--mcp-config', '{"mcpServers":{}}',
      '--disallowedTools', 'Agent', 'WebSearch', 'WebFetch', 'Workflow', 'Skill', 'ScheduleWakeup',
    ];
    if (capUsd != null) args.push('--max-budget-usd', String(capUsd));
    return { command: 'claude', args };
  }
  if (cli === 'agy') {
    const args = [
      '--print', prompt,
      '--model', model,
      '--effort', effort,
      '--output-format', 'stream-json',
      '--print-timeout', `${timeoutMinutes}m`,
      '--dangerously-skip-permissions',
      '--disable-slash-commands',
    ];
    return { command: 'agy', args };
  }
  if (cli === 'codex') {
    const args = [
      'exec', prompt,
      '--model', model,
      '-c', `model_reasoning_effort="${effort}"`,
      '--json',
      '--dangerously-bypass-approvals-and-sandbox',
      '--ephemeral',
      '--skip-git-repo-check',
    ];
    if (cwd) args.push('-C', cwd);
    return { command: 'codex', args };
  }
  if (cli === 'openai-api') {
    const script = process.platform === 'linux' ? OPENAI_AGENT_CONTAINER : OPENAI_AGENT_HOST;
    return {
      command: 'node',
      args: [script, '--model', model, '--effort', effort, '--prompt', prompt],
    };
  }
  throw new Error(`Unsupported CLI: ${cli}`);
}

/**
 * Computes USD from normalized token counts using a pinned per-1M-token price table.
 *
 * Normalized token contract (all providers):
 *   uncachedInput: input tokens billed at `inputPerM` (excludes cacheRead/cacheWrite)
 *   cacheRead:     cached input tokens billed at `cacheReadPerM`
 *   cacheWrite:    cache-creation input tokens billed at `cacheWritePerM`
 *   output:        total billable output tokens billed at `outputPerM` (already includes thinking/reasoning)
 */
export function estimateCostUsd(tokens, pricing) {
  if (!pricing || !tokens) return null;
  const n = (v) => (typeof v === 'number' && Number.isFinite(v) && v >= 0 ? v : 0);
  const total =
    (n(tokens.uncachedInput) * n(pricing.inputPerM) +
      n(tokens.cacheRead) * n(pricing.cacheReadPerM) +
      n(tokens.cacheWrite) * n(pricing.cacheWritePerM) +
      n(tokens.output) * n(pricing.outputPerM)) /
    1_000_000;
  return Math.round(total * 1e6) / 1e6;
}

/**
 * Parses NDJSON / JSON event streams from claude, agy, or codex into one normalized record.
 *
 * Provider-specific token inclusion rules:
 * - claude: `input_tokens` is uncached input; `cache_read_input_tokens` and
 *   `cache_creation_input_tokens` are additive; `output_tokens` includes thinking.
 * - agy: `input_tokens` includes `cache_read_tokens`; `output_tokens` includes
 *   `thinking_tokens` (verified: input_tokens + output_tokens === total_tokens).
 * - codex (OpenAI): `input_tokens` includes `cached_input_tokens`; `output_tokens`
 *   includes `reasoning_output_tokens`.
 */
export function parseCliEvents(cli, rawText, pricing = null) {
  const lines = String(rawText || '')
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean);
  const events = [];
  for (const line of lines) {
    try {
      events.push(JSON.parse(line));
    } catch {
      // ignore non-JSON diagnostic lines
    }
  }

  if (cli === 'claude') {
    const result = [...events].reverse().find((e) => e.type === 'result') || null;
    if (!result) return { ended: 'no-result', turns: null, tokens: null, costUsd: null, costSource: null };
    const u = result.usage || {};
    const uncachedInput = u.input_tokens ?? 0;
    const cacheRead = u.cache_read_input_tokens ?? 0;
    const cacheWrite = u.cache_creation_input_tokens ?? 0;
    const output = u.output_tokens ?? 0;
    const thinking = u.output_tokens_details?.thinking_tokens ?? 0;
    const tokens = {
      input: uncachedInput + cacheRead + cacheWrite,
      uncachedInput,
      cacheRead,
      cacheWrite,
      output,
      thinking,
    };
    const reported = typeof result.total_cost_usd === 'number' && Number.isFinite(result.total_cost_usd) ? result.total_cost_usd : null;
    return {
      ended: result.subtype || (result.is_error ? 'error' : 'success'),
      turns: result.num_turns ?? null,
      tokens,
      costUsd: reported ?? estimateCostUsd(tokens, pricing),
      costSource: reported != null ? 'cli-reported' : pricing ? 'price-table' : null,
    };
  }

  if (cli === 'agy') {
    const wrapped = [...events].reverse().find((e) => e.event === 'result' && e.result) || null;
    const result = wrapped ? wrapped.result : [...events].reverse().find((e) => typeof e.status === 'string' && e.usage) || null;
    if (!result) return { ended: 'no-result', turns: null, tokens: null, costUsd: null, costSource: null };
    const u = result.usage || {};
    const input = u.input_tokens ?? 0;
    const cacheRead = u.cache_read_tokens ?? 0;
    const uncachedInput = Math.max(0, input - cacheRead);
    const output = u.output_tokens ?? 0;
    const thinking = u.thinking_tokens ?? 0;
    const tokens = {
      input,
      uncachedInput,
      cacheRead,
      cacheWrite: 0,
      output,
      thinking,
    };
    return {
      ended: result.status === 'SUCCESS' ? 'success' : String(result.status).toLowerCase(),
      turns: result.num_turns ?? null,
      tokens,
      costUsd: estimateCostUsd(tokens, pricing),
      costSource: pricing ? 'price-table' : null,
    };
  }

  if (cli === 'codex' || cli === 'openai-api') {
    const completed = events.filter((e) => e.type === 'turn.completed');
    const failed = events.find((e) => e.type === 'turn.failed');
    if (completed.length === 0) {
      return { ended: failed ? 'error' : 'no-result', turns: null, tokens: null, costUsd: null, costSource: null };
    }
    let input = 0;
    let cacheRead = 0;
    let cacheWrite = 0;
    let output = 0;
    let thinking = 0;
    for (const ev of completed) {
      const u = ev.usage || {};
      input += u.input_tokens ?? 0;
      cacheRead += u.cached_input_tokens ?? 0;
      cacheWrite += u.cache_write_input_tokens ?? 0;
      output += u.output_tokens ?? 0;
      thinking += u.reasoning_output_tokens ?? 0;
    }
    const uncachedInput = Math.max(0, input - cacheRead - cacheWrite);
    const tokens = { input, uncachedInput, cacheRead, cacheWrite, output, thinking };
    return {
      ended: failed ? 'error' : 'success',
      turns: completed.length,
      tokens,
      costUsd: estimateCostUsd(tokens, pricing),
      costSource: pricing ? 'price-table' : null,
    };
  }

  throw new Error(`Unsupported CLI: ${cli}`);
}
