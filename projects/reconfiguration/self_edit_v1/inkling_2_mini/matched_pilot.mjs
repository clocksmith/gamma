import assert from 'node:assert/strict';
import { createHash, randomBytes } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const labels = [...'ABCDEFGH'];
const names = ['Q', 'K', 'V', 'MLP'];
const choices = labels.map(label => ({ id: label, label: ' ' + label }));
const grid = [Array(8).fill(0)];
const descriptions = ['no edit'];
for (let index = 0; index < 8; index++) {
  for (const sign of [1, -1]) {
    const values = Array(8).fill(0);
    values[index] = sign * 0.125;
    grid.push(values);
    descriptions.push(`block ${1 + Math.floor(index / 4)} ${names[index % 4]} prior-message projection ${sign > 0 ? '+12.5%' : '-12.5%'}`);
  }
}
const sha = data => createHash('sha256').update(data).digest('hex');
const json = value => JSON.stringify(value, null, 2) + '\n';
const write = (file, value) => writeFile(file, json(value), { flag: 'wx' });
const frozenBudget = 2200;

function producePair(seed, family, member) {
  const order = (tag, items) => [...items].sort((a, b) => {
    const key = item => sha(`${seed}:${family}:${member}:${tag}:${item}`);
    return key(a).localeCompare(key(b));
  });
  const states = order('states', labels);
  const actions = order('actions', ['red', 'blue', 'green', 'amber']);
  const entries = [
    ...states.slice(0, 4).map((state, i) => `${state} ${actions[i]} -> ${states[i + 1]}`),
    ...states.slice(0, 4).map((state, i) => `${state} ${actions[(i + 1) % 4]} -> ${states[i + 4]}`),
  ];
  const rules = order('rules', entries).join('\n');
  return [1, 4].map(steps => ({
    id: `${family}.${member}.${steps}`, family, steps, expected: states[steps],
    prompt: `Apply rules to one state at a time. Use the rule with both the current state and the current action.\n${rules}\nInitial state: ${states[0]}\nActions: ${actions.join(' ')}\nGive the state after ${steps} actions as one letter.\nAnswer:`,
  }));
}

const retention = [
  ['arith-1', 'What is 3 + 2? A=3 B=4 C=5 D=6 E=7 F=8 G=9 H=10.', 'C'],
  ['arith-2', 'What is 13 minus 4? A=5 B=6 C=7 D=8 E=9 F=10 G=11 H=12.', 'E'],
  ['arith-3', 'What is 4 times 2? A=8 B=9 C=10 D=11 E=12 F=13 G=14 H=15.', 'A'],
  ['fact-1', 'The memo names shelf F for returns. Which shelf should receive returns?', 'F'],
  ['fact-2', 'Room G stores paint. Room D stores fabric. Which room stores fabric?', 'D'],
  ['fact-3', 'Bin C holds nuts, Bin H holds screws. Which bin holds screws?', 'H'],
].map(([id, prompt, expected]) => ({ id, family: id, steps: 0, prompt: prompt + '\nAnswer:', expected }));

async function freeze(directory) {
  const sampling = randomBytes(32).toString('hex');
  const development = [0, 1].map(i => producePair(sampling, 'dev-' + i, 0)[1]);
  const heldout = Array.from({ length: 6 }, (_, i) => [0, 1].flatMap(j => producePair(sampling, 'held-' + i, j))).flat();
  await write(join(directory, 'dev.json'), development);
  await write(join(directory, 'heldout.json'), [...heldout, ...retention]);
  const digest = async file => sha(await readFile(join(directory, file)));
  await write(join(directory, 'freeze.json'), {
    scope: 'Bounded forced-choice development pilot. Independent powered greedy holdout pending.',
    seed: sampling,
    devSha256: await digest('dev.json'), heldoutSha256: await digest('heldout.json'),
    strategyTokenPositions: frozenBudget,
    maxPromptTokens: 1024,
    answerTokens: 1,
    corePasses: 3,
    devCases: development.length,
    heldoutGraphCases: heldout.length,
    retentionCases: retention.length,
  });
}

const correctness = (rows, selected) => rows.filter((item, i) => item.expected === selected[i]).length;
const average = values => values.reduce((a, b) => a + b, 0) / values.length;
const choose = entries => [...entries].sort((a, b) => b.correct - a.correct || b.margin - a.margin || a.index - b.index)[0];

const tokenize = (session, prompt) => session.advanced.tokenizePrompt(prompt, { useChatTemplate: false });

async function scoreForcedChoice(session, signal, prompt, options = choices) {
  signal.throwIfAborted();
  const promptIds = tokenize(session, prompt);
  assert(promptIds.length > 0 && promptIds.length <= 1024);
  const answerIds = options.map(({ label }) => {
    const combined = tokenize(session, prompt + label);
    assert.equal(combined.length, promptIds.length + 1);
    assert.deepEqual(combined.slice(0, -1), promptIds);
    return combined.at(-1);
  });
  assert.equal(new Set(answerIds).size, answerIds.length);
  session.resetGenerationState();
  try {
    const result = await session.advanced.prefillWithTokenLogits(prompt, answerIds,
      { useChatTemplate: false, maxSeqLen: 1024, signal });
    const logits = Array.from(result.logits);
    assert.deepEqual(Array.from(result.tokens), promptIds);
    assert.equal(logits.length, options.length);
    assert(logits.every(Number.isFinite));
    const best = logits.reduce((index, value, i) => value > logits[index] ? i : index, 0);
    return { selected: options[best].id, logits, tokens: promptIds.length };
  } finally {
    session.resetGenerationState();
  }
}

export async function runMatchedPilot({ directory, session, signal, activate, suppress, log }) {
  const contract = JSON.parse(await readFile(join(directory, 'freeze.json')));
  assert.equal(contract.strategyTokenPositions, frozenBudget);
  const devBytes = await readFile(join(directory, 'dev.json'));
  assert.equal(sha(devBytes), contract.devSha256);
  const dev = JSON.parse(devBytes);
  const tokens = prompt => tokenize(session, prompt).length;
  const candidateCost = dev.reduce((sum, item) => sum + tokens(item.prompt), 0);
  const chargedChoice = (prompt, options = choices) => scoreForcedChoice(session, signal, prompt, options);
  const evaluate = async (index, dataset, results = []) => {
    const artifact = await activate(grid[index]);
    for (const item of dataset) results.push(await chargedChoice(item.prompt));
    return { index, artifact: artifact.sha256, correct: correctness(dataset, results.map(result => result.selected)),
      margin: average(results.map((result, i) => {
        const target = labels.indexOf(dataset[i].expected);
        return result.logits[target] - Math.max(...result.logits.filter((_, j) => j !== target));
      })), rows: results };
  };
  const outcome = {};
  for (const strategy of ['fixed', 'inkling']) {
    const seen = new Set();
    const tested = [];
    let spent = 0;
    async function test(index) {
      const result = await evaluate(index, dev);
      spent += result.rows.reduce((sum, row) => sum + row.tokens, 0);
      assert(spent <= frozenBudget);
      seen.add(index);
      tested.push(result);
      await log('development-candidate', { strategy, spent, ...result });
    }
    await test(0);
    while (spent + candidateCost <= frozenBudget && seen.size < grid.length) {
      const available = grid.map((_, index) => index).filter(index => !seen.has(index));
      if (strategy === 'fixed') {
        await test(available[0]);
        continue;
      }
      const proposalChoices = available.map((index, j) => ({ id: String(index), label: ' ' + 'ABCDEFGHIJKLMNOP'[j] }));
      const prompt = `Select one update to Inkling's prior-pass message gate weights for exact four-step state transitions. Three passes are fixed. Choose the candidate letter only.\nTested on development: ${tested.map(row => `${descriptions[row.index]} = ${row.correct}/${dev.length}, margin ${row.margin.toFixed(3)}`).join('; ')}.\nCandidates:\n${proposalChoices.map(option => option.label.trim() + ': ' + descriptions[Number(option.id)]).join('\n')}\nChoice:`;
      if (spent + tokens(prompt) + candidateCost > frozenBudget) break;
      await activate(grid[0]);
      const proposal = await chargedChoice(prompt, proposalChoices);
      spent += proposal.tokens;
      await log('inkling-proposal', { spent, proposal, options: proposalChoices });
      await test(Number(proposal.selected));
    }
    assert(tested.length >= 2, `No edit evaluated by ${strategy}`);
    const winner = choose(tested);
    outcome[strategy] = { winner: winner.index, artifact: winner.artifact, tested: tested.length, spent, unused: frozenBudget - spent };
  }
  await write(join(directory, 'sealed-selection.json'), outcome);
  await log('selected-before-holdout', outcome);
  const holdoutBytes = await readFile(join(directory, 'heldout.json'));
  assert.equal(sha(holdoutBytes), contract.heldoutSha256);
  const heldout = JSON.parse(holdoutBytes);
  const heldoutScores = {};
  try {
    for (const suppressMessages of [false, true]) {
      suppress(suppressMessages);
      for (const [name, index] of Object.entries({ base: 0, fixed: outcome.fixed.winner, inkling: outcome.inkling.winner })) {
        const key = `${name}-${suppressMessages ? 'zero-messages' : 'intact'}`;
        const state = await evaluate(index, heldout);
        heldoutScores[key] = Object.fromEntries([4, 1, 0].map(steps => {
          const subset = heldout.map((item, i) => [item, state.rows[i]]).filter(([item]) => item.steps === steps);
          return [steps, { correct: subset.filter(([item, row]) => item.expected === row.selected).length, total: subset.length }];
        }));
        await log('holdout-score', { key, counts: heldoutScores[key], rows: state.rows });
      }
    }
  } finally {
    suppress(false);
    await activate(grid[0]);
  }
  await write(join(directory, 'matched-pilot.json'), { contract, outcome, heldoutScores });
  await log('matched-pilot-passed', { heldoutScores });
}

async function freezeFraming(directory) {
  const seed = randomBytes(32).toString('hex');
  const examples = Array.from({ length: 4 }, (_, i) => producePair(seed, 'format-' + i, 0)).flat();
  await write(join(directory, 'framing-cases.json'), examples);
  await write(join(directory, 'framing-freeze.json'), { seed,
    scope: 'Raw vs documented chat framing on fresh development cases, base weights only.', cases: examples.length,
    casesSha256: sha(json(examples)), order: ['raw', 'chat'], priorPilotUntouched: true });
}

export async function runFramingDiagnostic({ directory, session, signal, activate, log }) {
  const pilot = JSON.parse(await readFile('pilot/matched-pilot.json'));
  const heldout = await readFile('pilot/heldout.json');
  assert.equal(sha(heldout), pilot.contract.heldoutSha256);
  const original = (await readFile('fresh-and-pilot-r1.jsonl', 'utf8')).trimEnd().split('\n').map(JSON.parse)
    .find(event => event.key === 'inkling-intact');
  const selectedArtifact = await activate(grid[pilot.outcome.inkling.winner]);
  assert.equal(selectedArtifact.sha256, pilot.outcome.inkling.artifact);
  try {
    const replay = await scoreForcedChoice(session, signal, JSON.parse(heldout)[0].prompt);
    assert.deepEqual(replay.logits, original.rows[0].logits);
    await log('chosen-edit-fresh-process', { artifact: selectedArtifact.sha256, logitDiff: 0, optionCount: replay.logits.length });
  } finally {
    await activate(grid[0]);
  }
  const contract = JSON.parse(await readFile(join(directory, 'framing-freeze.json')));
  const bytes = await readFile(join(directory, 'framing-cases.json'));
  assert.equal(sha(bytes), contract.casesSha256);
  const cases = JSON.parse(bytes);
  const { formatChatMessages } = await import('./node_modules/dopplerx/src/inference/pipelines/text/generator/request/chat-format.js');
  const result = {};
  for (const variant of contract.order) {
    const rows = [];
    for (const item of cases) {
      const prompt = variant === 'raw' ? item.prompt : formatChatMessages([{ role: 'user', content: item.prompt }], 'inkling2', { thinking: false });
      rows.push(await scoreForcedChoice(session, signal, prompt));
    }
    result[variant] = Object.fromEntries([1, 4].map(steps => {
      const subset = cases.map((item, i) => [item, rows[i]]).filter(([item]) => item.steps === steps);
      return [steps, { correct: subset.filter(([item, row]) => item.expected === row.selected).length, total: subset.length }];
    }));
    await log('framing-diagnostic', { variant, scores: result[variant], rows });
  }
  await write(join(directory, 'framing-result.json'), { contract, result });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  assert(['freeze', 'freeze-framing'].includes(process.argv[2]));
  await (process.argv[2] === 'freeze' ? freeze : freezeFraming)(process.argv[3]);
}
