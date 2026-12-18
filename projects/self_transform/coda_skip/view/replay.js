'use strict';
(() => {
  const el = id => document.getElementById(id);
  const data = JSON.parse(el('records').textContent);
  const number = n => (n >= 0 ? '+' : '') + n.toFixed(4);
  const vote = n => n ? 'Yes' : 'No';
  const word = b => b.positive ? 'Eligible?' : 'Ineligible?';
  const set = (id, text) => {el(id).textContent = text;};
  const state = () => data.find(b => b.round === Number(el('round').value)
    && b.positive === Boolean(Number(el('wording').value)));
  const take = (batch, id) => batch.rows.find(r => r.id === id);
  const annotate = (element, value) => {element.textContent = value; return element;};
  const node = (kind, value) => annotate(document.createElement(kind), value);
  const select = () => {
    const batch = state();
    const row = take(batch, el('job').value);
    for (const b of el('rows').children) b.setAttribute('aria-pressed', String(b.value === row.id));
    set('selection', row.id + ' · ' + word(batch));
    set('status', row.status === 'Called' ? (row.accept ? 'Reply accepted' : 'Reply declined')
      : row.status === 'Read' ? 'Read, no call' : 'Pass one skipped');
    set('explain', row.status === 'Skipped'
      ? 'Even the upper bound of ' + number(row.upper) + ' fell below the cutoff of ' + number(batch.cut) + '.'
      : row.status === 'Called' ? 'The full score ranked in the top five. Inkling consulted Qwen.'
        : 'The bound left room for a call. The full score fell outside the top five.');
    set('score', 'Upper bound ' + number(row.upper) + ' · Full score ' + number(row.exact));
    set('question', row.question);
    set('item', row.item);
    const both = [true, false].map(sign => take(data.find(
      b => b.round === batch.round && b.positive === sign), row.id));
    el('answers').replaceChildren();
    for (const [label, get] of [['Inkling', r => vote(r.local)],
      ['Qwen', r => r.status === 'Called' ? vote(r.peer) : 'No call'],
      ['Final', r => vote(r.final)], ['Correct', r => vote(r.truth)]]) {
      const tr = document.createElement('tr');
      const th = node('th', label);
      th.scope = 'row';
      tr.append(th);
      for (const r of both) {
        const cell = node('td', get(r));
        if (label === 'Final') cell.className = r.truth === r.final ? 'good' : 'bad';
        tr.append(cell);
      }
      el('answers').append(tr);
    }
    const right = both.filter(r => r.final === r.truth).length;
    set('pair', ['Both answers were wrong.', 'The answers contradict each other.', 'Both answers were correct.'][right]);
  };
  const render = () => {
    const batch = state();
    const pos = +el('wording').value;
    const example = batch.rows.find(r => r.status === 'Skipped') || batch.rows[0];
    const picked = (el('job').value || example.id).slice(0,3);
    el('job').replaceChildren();
    for (const id of batch.rows.map(r => r.id).sort()) {
      const option = new Option(id.slice(0,3),id);
      option.selected = id.startsWith(picked);
      el('job').add(option);
    }
    const skipped = batch.rows.filter(r => r.status === 'Skipped').length;
    set('tally', skipped + ' of 20 first reads skipped · 5 calls');
    set('timing', 'Full ' + batch.full.toFixed(2) + ' s · Shortcut ' + batch.shortcut.toFixed(2) + ' s');
    set('cut', number(batch.cut));
    const pools = data.filter(b => b.round === batch.round).flatMap(b => b.rows);
    const lo = Math.min(...pools.map(r => r.exact));
    const hi = Math.max(...pools.map(r => r.upper));
    set('lo',number(lo));
    set('hi',number(hi));
    const percent = x => 100 * (x - lo) / (hi - lo || 1);
    el('rows').replaceChildren();
    batch.rows.forEach((r,i) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.value = r.id;
      btn.className = r.status.toLowerCase();
      if (i === 19-skipped && skipped) btn.classList.add('cutline');
      btn.setAttribute('aria-label', [r.id, pos ? 'eligible' : 'ineligible', r.status,
        'bound ' + number(r.upper), 'score ' + number(r.exact)].join(', '));
      const track = document.createElement('span');
      track.className = 'track';
      track.setAttribute('aria-hidden','true');
      for (const [kind, at] of [['rule', batch.cut],['range', r.exact],['tick',r.upper],['dot',r.exact]]) {
        const mark = document.createElement('i');
        mark.className = kind;
        mark.style.left = percent(at) + '%';
        if (kind === 'range') mark.style.width = (percent(r.upper)-percent(r.exact)) + '%';
        track.append(mark);
      }
      btn.append(node('span',r.id.slice(0,3)), track, node('span',r.status));
      btn.addEventListener('click', event => {
        el('job').value=r.id;
        select();
        if (event.detail && matchMedia('(max-width:810px)').matches) {
          document.querySelector('#bounds aside').scrollIntoView({block:'start'});
        }
      });
      el('rows').append(btn);
    });
    select();
  };
  for (let t=1; t<=12; t++) el('round').add(new Option(t,t));
  el('wording').addEventListener('change', render);
  el('round').addEventListener('change', render);
  el('job').addEventListener('change', select);
  render();
})();
