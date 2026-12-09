import fs from 'node:fs';
import path from 'node:path';

export const SHA = /^[a-f0-9]{40}$/;
const ID = /^[A-Za-z0-9][A-Za-z0-9_-]*$/;

export function readReceipt(file) {
  try {
    const value = JSON.parse(fs.readFileSync(file, 'utf8'));
    if (!value || typeof value !== 'object' || Array.isArray(value)) {
      throw new Error('expected an object');
    }
    return { value };
  } catch (error) {
    if (error.code === 'ENOENT') return { missing: true };
    return { error: String(error.message) };
  }
}

export function assignments(config) {
  const { app, id } = config.task ?? {};
  const arms = Object.keys(config.arms ?? {}).sort();
  const agents = Object.keys(config.agents ?? {}).sort();
  const reps = config.chainsPerArmPerAgent;
  const links = config.links;
  if (![app, id, ...arms, ...agents, ...(Array.isArray(links) ? links : [])].every((x) => typeof x === 'string' && ID.test(x)) ||
      arms.length !== 2 || !agents.length || !Number.isInteger(reps) || reps < 1 ||
      !Array.isArray(links) || !links.length || new Set(links).size !== links.length) {
    throw new Error('Invalid matched benchmark config');
  }
  return agents.flatMap((agentId) => Array.from({ length: reps }, (_, i) => i + 1).flatMap((rep) =>
    arms.map((armId) => ({
      task: id,
      agentId,
      armId,
      rep,
      runId: [app, agentId, armId, rep].join('-'),
    })),
  ));
}

export function receiptAt(root, run, name) {
  return readReceipt(path.join(root, 'runs', run.runId, name + '.json'));
}

export function matchingIdentity(row, record, link) {
  return (record.runId === undefined || record.runId === row.runId) &&
    (record.agentId === undefined || record.agentId === row.agentId) &&
    (record.armId === undefined || record.armId === row.armId) &&
    (record.rep === undefined || record.rep === row.rep) &&
    (record.link === undefined || record.link === link);
}

export function commandOptions(argv, names) {
  const result = {};
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i]?.slice(2);
    if (!argv[i]?.startsWith('--') || !names.includes(key) ||
        Object.hasOwn(result, key) || !argv[i + 1] || argv[i + 1].startsWith('--')) {
      throw new Error('Invalid or duplicate flag: ' + argv[i]);
    }
    result[key] = argv[i + 1];
  }
  if (!result.config || !result.state) throw new Error('Explicit --config and --state are required');
  return result;
}
