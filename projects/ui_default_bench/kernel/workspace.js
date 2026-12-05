// Shared, framework-free data for every arm. Arms import this file unmodified.
// Everything is derived from a seed, so two arms given the same seed render the
// same threads, the same messages and the same streamed tokens.

/** Small deterministic generator (mulberry32). */
export function createRandom(seed) {
  let state = seed >>> 0;
  return function next() {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const WORDS = (
  'the of and to in is that for it as was with be by on not he this are or his from at which ' +
  'but have an had they you were their one all we can her has there been if more when will ' +
  'would who so no out up said what its about than into them only other time new some could ' +
  'these two may first then do any like my now over such our man me even most made after also ' +
  'did many before must through years where much your way well down should because each just ' +
  'those people how too little state good very make world still own see men work long get here ' +
  'between both life being under never day same another know while last might us great old year ' +
  'off come since against go came right used take three'
).split(' ');

function pick(random, list) {
  return list[Math.floor(random() * list.length)];
}

/** One token is a word plus its trailing space, as a streaming model would send it. */
export function makeTokens(seed, count) {
  const random = createRandom(seed);
  const tokens = new Array(count);
  for (let i = 0; i < count; i += 1) {
    const word = pick(random, WORDS);
    const endsSentence = random() < 0.08;
    tokens[i] = endsSentence ? `${word}. ` : `${word} `;
  }
  return tokens;
}

function makeText(random, wordCount) {
  let text = '';
  for (let i = 0; i < wordCount; i += 1) text += `${pick(random, WORDS)} `;
  return text.trimEnd();
}

/**
 * Build the starting workspace.
 * @param {{seed:number, threads:number, turnsPerThread:number}} options
 * @returns {{threads: Array<{id:string,title:string,unread:number,messages:Array<{id:string,role:'user'|'assistant',text:string}>}>}}
 */
export function makeWorkspace({ seed, threads, turnsPerThread }) {
  const random = createRandom(seed);
  const list = new Array(threads);
  for (let t = 0; t < threads; t += 1) {
    const messages = [];
    for (let turn = 0; turn < turnsPerThread; turn += 1) {
      messages.push({
        id: `t${t}-m${turn * 2}`,
        role: 'user',
        text: makeText(random, 8 + Math.floor(random() * 24)),
      });
      messages.push({
        id: `t${t}-m${turn * 2 + 1}`,
        role: 'assistant',
        text: makeText(random, 40 + Math.floor(random() * 160)),
      });
    }
    list[t] = {
      id: `t${t}`,
      title: makeText(random, 3 + Math.floor(random() * 4)),
      unread: 0,
      messages,
    };
  }
  return { threads: list };
}

/** Rows for the keyed-list calibration scenario. */
export function makeRows(seed, count, firstId = 1) {
  const random = createRandom(seed);
  const rows = new Array(count);
  for (let i = 0; i < count; i += 1) {
    rows[i] = { id: firstId + i, label: makeText(random, 3) };
  }
  return rows;
}
