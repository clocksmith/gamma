#!/usr/bin/env node
// Minimal, zero-dependency OpenAI Responses API coding agent for Stage 3.
// Runs inside the Stage 3 Docker sandbox with four local tools (read_file,
// write_file, edit_file, run_command) and emits NDJSON turn.completed events
// with exact OpenAI usage counters (input_tokens, cached_input_tokens,
// output_tokens, reasoning_output_tokens) so spend is accounted deterministically.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

function parseArgs(argv) {
  const out = { model: 'gpt-6.2-sol', effort: 'medium', maxTurns: 60, prompt: '' };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === '--model') out.model = argv[++i];
    else if (argv[i] === '--effort') out.effort = argv[++i];
    else if (argv[i] === '--max-turns') out.maxTurns = Number(argv[++i]);
    else if (argv[i] === '--prompt') out.prompt = argv[++i];
  }
  return out;
}

const TOOLS = [
  {
    type: 'function',
    name: 'read_file',
    description: 'Read a UTF-8 file relative to the repository root.',
    parameters: {
      type: 'object',
      properties: { path: { type: 'string' } },
      required: ['path'],
    },
  },
  {
    type: 'function',
    name: 'write_file',
    description: 'Create or overwrite a UTF-8 file relative to the repository root.',
    parameters: {
      type: 'object',
      properties: { path: { type: 'string' }, content: { type: 'string' } },
      required: ['path', 'content'],
    },
  },
  {
    type: 'function',
    name: 'edit_file',
    description: 'Replace an exact substring in a UTF-8 file relative to the repository root.',
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string' },
        target: { type: 'string' },
        replacement: { type: 'string' },
      },
      required: ['path', 'target', 'replacement'],
    },
  },
  {
    type: 'function',
    name: 'run_command',
    description: 'Run a shell command in the repository root and return exit code, stdout, and stderr.',
    parameters: {
      type: 'object',
      properties: { command: { type: 'string' } },
      required: ['command'],
    },
  },
];

function safePath(rel) {
  const cwd = process.cwd();
  const abs = path.resolve(cwd, rel);
  if (abs !== cwd && !abs.startsWith(cwd + path.sep)) {
    throw new Error(`Path escapes repository root: ${rel}`);
  }
  return abs;
}

function runTool(name, argsJson) {
  try {
    const args = JSON.parse(argsJson || '{}');
    if (name === 'read_file') {
      const text = fs.readFileSync(safePath(args.path), 'utf8');
      return text.length > 48_000 ? text.slice(0, 48_000) + '\n...[truncated]' : text;
    }
    if (name === 'write_file') {
      const abs = safePath(args.path);
      fs.mkdirSync(path.dirname(abs), { recursive: true });
      fs.writeFileSync(abs, String(args.content ?? ''));
      return `Wrote ${args.path} (${Buffer.byteLength(String(args.content ?? ''))} bytes)`;
    }
    if (name === 'edit_file') {
      const abs = safePath(args.path);
      const src = fs.readFileSync(abs, 'utf8');
      if (!src.includes(args.target)) return `ERROR: target not found in ${args.path}`;
      fs.writeFileSync(abs, src.replace(args.target, args.replacement));
      return `Edited ${args.path}`;
    }
    if (name === 'run_command') {
      const res = spawnSync('bash', ['-lc', String(args.command || '')], {
        cwd: process.cwd(),
        encoding: 'utf8',
        timeout: 180_000,
        maxBuffer: 8 * 1024 * 1024,
      });
      const combined = `exit=${res.status}\n${res.stdout || ''}${res.stderr ? `\nSTDERR:\n${res.stderr}` : ''}`;
      return combined.length > 24_000 ? combined.slice(-24_000) : combined;
    }
    return `ERROR: unknown tool ${name}`;
  } catch (err) {
    return `ERROR: ${err.message || err}`;
  }
}

async function callResponses(apiKey, body) {
  const res = await fetch('https://api.openai.com/v1/responses', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(`OpenAI API ${res.status}: ${JSON.stringify(data)}`);
  }
  return data;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const apiKey = process.env.OPENAI_API_KEY;
  if (!apiKey) {
    console.log(JSON.stringify({ type: 'turn.failed', error: { message: 'Missing OPENAI_API_KEY' } }));
    process.exit(1);
  }

  let input = [
    {
      role: 'system',
      content:
        'You are a careful coding agent working inside a git repository. Use the provided tools to inspect, edit, build, and test the repository. When finished and verified, reply concisely with a summary.',
    },
    { role: 'user', content: opts.prompt },
  ];
  let previousResponseId = null;

  for (let turn = 1; turn <= opts.maxTurns; turn += 1) {
    const req = {
      model: opts.model,
      reasoning: { effort: opts.effort },
      tools: TOOLS,
      input,
    };
    if (previousResponseId) req.previous_response_id = previousResponseId;

    let resp;
    try {
      resp = await callResponses(apiKey, req);
    } catch (err) {
      console.log(JSON.stringify({ type: 'turn.failed', error: { message: String(err.message || err) } }));
      process.exit(1);
    }

    const u = resp.usage || {};
    console.log(
      JSON.stringify({
        type: 'turn.completed',
        model: resp.model || opts.model,
        usage: {
          input_tokens: u.input_tokens ?? 0,
          cached_input_tokens: u.input_tokens_details?.cached_tokens ?? 0,
          cache_write_input_tokens: 0,
          output_tokens: u.output_tokens ?? 0,
          reasoning_output_tokens: u.output_tokens_details?.reasoning_tokens ?? 0,
        },
      }),
    );

    previousResponseId = resp.id;
    const toolCalls = (resp.output || []).filter((item) => item.type === 'function_call');
    if (toolCalls.length === 0) {
      process.exit(0);
    }

    input = toolCalls.map((tc) => ({
      type: 'function_call_output',
      call_id: tc.call_id,
      output: runTool(tc.name, tc.arguments),
    }));
  }

  console.log(JSON.stringify({ type: 'turn.failed', error: { message: `Reached maxTurns (${opts.maxTurns})` } }));
  process.exit(1);
}

main();
