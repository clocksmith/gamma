(() => {
  'use strict';
  const root = document.getElementById('inkling-review');
  const el = id => root.querySelector('#' + id);
  const data = JSON.parse(document.getElementById('inkling-records').textContent);
  const rows = data.rows;
  const meanings = ['Qwen only', 'Inkling only', 'Neither', 'Both'];
  const decisions = ['Skipped', 'Declined', 'Used'];
  const effects = [
    ['Missed repair', 'Rejected repair', 'Repaired'],
    ['Kept correct', 'Prevented loss', 'Spoiled'],
    ['Still wrong', 'Still wrong', 'Still wrong'],
    ['Kept correct', 'Kept correct', 'Still correct']
  ];
  const vote = v => v ? 'Yes' : 'No';
  const action = (r, arm, mode) => !r.selected[arm] ? 0 :
    (mode === 'always' || r.adopt[arm]) ? 2 : 1;
  const type = r => r.local !== r.peer ? Number(r.local === r.truth) : 2 + Number(r.local === r.truth);
  const change = x => x > 0 ? '+' + x : String(x);
  const symbol = (i, j) => j === 2 && i < 2 ? (i ? '-' : '+') : '';
  const selector = el('signal'), mode = el('mode'), record = el('record');
  let selected, buckets;
  el('sample').textContent = data.sample + ' · ' + rows.length + ' requests · Inkling ' +
    data.local + ' correct · Qwen ' + data.peer + ' correct';

  function save() {
    if (!window.openai?.setWidgetState) return;
    const modelContent = {method: selector.value, adoption: mode.value, request: record.value};
    window.openai.setWidgetState({modelContent, privateContent: null}).catch(() => {});
  }

  function detail() {
    const row = rows.find(r => r.id === record.value);
    const i = type(row), j = action(row, selector.value, mode.value);
    el('effect').textContent = effects[i][j];
    el('rule').textContent = row.question;
    el('item').textContent = row.item;
    el('votes').textContent = 'Inkling ' + vote(row.local) + ' · Qwen ' + vote(row.peer) +
      ' · Verified ' + vote(row.truth);
    const cost = j === 0 ? 'No call' : row.bytes + ' bytes sent · ' + (row.ms / 1000).toFixed(2) + ' s';
    el('ranking').textContent = 'Round ' + row.round + ' · Priority ' + row.rank[selector.value] +
      ' of ' + data.width + ' · Top ' + (data.width / 4) + ' consulted · ' + cost;
  }

  function inspect(index, key) {
    selected = index;
    el('outcomes').querySelectorAll('button').forEach(b =>
      b.setAttribute('aria-pressed', String(Number(b.value) === selected)));
    record.replaceChildren(...buckets[index].map(r => new Option(r.id, r.id)));
    if (buckets[index].some(r => r.id === key)) record.value = key;
    detail();
  }

  function refresh(key) {
    const m = selector.value, gate = mode.value;
    buckets = Array.from({length: 12}, () => []);
    for (const r of rows) buckets[3 * type(r) + action(r, m, gate)].push(r);
    const repairs = buckets[2].length, losses = buckets[5].length;
    const called = rows.filter(r => r.selected[m]);
    const net = repairs - losses;
    el('total').textContent = (data.local + net) + '/' + rows.length + ' correct';
    el('net').textContent = repairs + ' repaired · ' + losses + ' spoiled · ' + change(net) + ' net';
    const seconds = (data.baseMs + data.branchMs[m] + called.reduce((a, r) => a + r.ms, 0)) / 1000;
    el('cost').textContent = called.length + ' calls · ' +
      called.reduce((a, r) => a + r.tokens, 0).toLocaleString('en-US') +
      ' shared tokens · ' + seconds.toFixed(2) + ' s combined';
    const table = el('outcomes');
    table.replaceChildren();
    meanings.forEach((label, i) => {
      const tr = document.createElement('tr');
      const th = document.createElement('th');
      th.scope = 'row';
      th.textContent = label;
      tr.append(th);
      decisions.forEach((kind, j) => {
        const td = document.createElement('td');
        td.className = 'text-center';
        const index = 3 * i + j, count = buckets[index].length;
        if (count) {
          const b = document.createElement('button');
          b.className = 'btn tabular-nums';
          b.type = 'button';
          b.value = index;
          b.textContent = symbol(i, j) + count;
          b.setAttribute('aria-label', [label, kind, effects[i][j], count + ' requests'].join(', '));
          b.onclick = () => { inspect(index); save(); };
          td.append(b);
        } else td.textContent = '0';
        tr.append(td);
      });
      table.append(tr);
    });
    const next = buckets.findIndex(list => list.some(r => r.id === key));
    const fallback = [2, 5, 1, 4, 0, 3, 8, 11, 6, 9].find(i => buckets[i].length);
    inspect(next >= 0 ? next : fallback, key);
  }

  function restore(state) {
    const values = state?.modelContent;
    if (values && Object.hasOwn(data.branchMs, values.method)) selector.value = values.method;
    if (['gated', 'always'].includes(values?.adoption)) mode.value = values.adoption;
    refresh(values?.request);
  }
  for (const node of [selector, mode]) node.onchange = () => { refresh(record.value); save(); };
  record.onchange = () => { detail(); save(); };
  window.addEventListener('openai:set_globals', ({detail}) => {
    if (detail?.globals?.widgetState) restore(detail.globals.widgetState);
  });
  restore(window.openai?.widgetState);
})();
