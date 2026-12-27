// Optional offline development input. Supply an existing GGUF and a local
// node-llama-cpp installation. No inference service or automatic downloads.
import {createRequire} from 'node:module';
import {createHash} from 'node:crypto';
import {createReadStream, readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const pilotPrompts = [
  'Write a short story about a lost umbrella at a train station.\nOnce',
  'Explain the seasons to a child in three paragraphs.\nThe',
  'Give a detailed comparison of a bicycle and a sailboat.\nA',
  'Write a guide to organizing a library by subject.\nFirst,',
  'Complete this Python function and add unit tests.\ndef unique_in_order(items):\n    """Return distinct items in insertion order."""\n    ',
  'Write a JavaScript function that groups objects by key. Include an example.\nfunction groupBy(',
  'Continue the following list up to 100.\n1, 2, 3, 4, 5, 6, 7, 8,',
  'Repeat this sequence for twenty more lines.\nred blue green\nred blue green\nred blue green\n',
];
const [file, packageRoot, split] = process.argv.slice(2);
if (split && !['train', 'evaluation'].includes(split)) throw Error('Unknown split');
const groups = split && JSON.parse(readFileSync(new URL('./prompts.json', import.meta.url), 'utf8'))[split];
const prompts = groups ? Object.values(groups).flat() : pilotPrompts;
if (!file || !packageRoot) throw Error('Usage: node capture.mjs MODEL.gguf DIRECTORY_WITH_NODE_MODULES');
const entry = createRequire(resolve(packageRoot, 'package.json')).resolve('node-llama-cpp');
const {getLlama} = await import(pathToFileURL(entry));
const hash = createHash('sha256');
for await (const chunk of createReadStream(file)) hash.update(chunk);
const llama = await getLlama({gpu: false, build: 'never'});
try {
  const model = await llama.loadModel({modelPath: resolve(file), gpuLayers: 0});
  const cases = [];
  for (const prompt of prompts) {
    const context = await model.createContext({contextSize: 512, threads: 3});
    try {
      const seq = context.getSequence();
      const input = model.tokenize(prompt);
      const opts = {temperature: 0, seed: 6};
      // The first token is the already emitted anchor. The only scores the
      // proposed shortlist can see come from that same prefill row.
      const first = seq.evaluateWithMetadata(input, {probabilities: true}, opts);
      const {value, done} = await first.next();
      if (done || !value.probabilities) throw Error('missing prefill distribution');
      await first.return();
      const ranked = [...value.probabilities].sort((a,b) => b[1] - a[1] || a[0] - b[0]);
      const anchor = value.token;
      if (ranked[0][0] !== anchor || seq.nextTokenIndex !== input.length) throw Error('anchor/cache mismatch');
      const output = [];
      for await (const token of seq.evaluate([anchor], opts)) {
        output.push(token);
        if (output.length === 65) break;
      }
      const group = groups ? Object.keys(groups).find(key => groups[key].includes(prompt)) : undefined;
      cases.push({prompt, group, input, anchor, top: ranked.slice(0, 64).map(([id]) => id), output});
      console.error('completed', cases.length, 'continuation tokens', output.length);
    } finally {
      await context.dispose();
    }
  }
  console.log(JSON.stringify({sha256: hash.digest('hex'), cases}));
} finally {
  await llama.dispose();
}
