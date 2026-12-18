'use strict';
const {strict: assert} = require('node:assert');
const {pathToFileURL} = require('node:url');
const {resolve} = require('node:path');
const {chromium} = require('playwright');

(async () => {
  const browser = await chromium.launch({args:['--disable-gpu']});
  try {
    const url = pathToFileURL(resolve(process.argv[2])).href;
    const errors = [];
    for (const width of [320,390,720,910,1240]) {
      const tab = await browser.newPage({offline:true,viewport:{width,height:1080},
        hasTouch:width<=390, colorScheme:[320,910].includes(width)?'dark':'light'});
      tab.on('pageerror', e => errors.push(e.message));
      tab.on('request', r => {if (r.url() !== url) errors.push(r.url());});
      await tab.goto(url);
      const counts = await tab.evaluate(() => {
        const el = name => document.getElementById(name);
        const records = JSON.parse(el('records').textContent);
        const all = new Set();
        const check = (v, k) => { if (!v) throw new Error(k); };
        const set = (id, v) => {
          el(id).value = v;
          el(id).dispatchEvent(new Event('change'));
        };
        const vote = a => a ? 'Yes' : 'No';
        let skipped = 0, calls = 0;
        for (const b of records) {
          set('round', b.round);
          set('wording', +b.positive);
          const nodes = [...el('rows').children];
          check(nodes.length === 20,'20 jobs');
          check(b.rows.filter(r=> r.status==='Called').length===5,'calls');
          for (const [i, btn] of nodes.entries()) {
            const r = b.rows[i];
            btn.click();
            check(btn.value === r.id && el('job').value===r.id,'job');
            check(btn.getAttribute('aria-pressed')==='true','selection');
            check(r.item===el('item').textContent && r.question===el('question').textContent, 'content');
            const visible = [...el('answers').querySelectorAll('tr')];
            check(visible.length===4,'pair');
            for (const side of [true,false]) {
              const other = records.find(x => x.round===b.round && x.positive===side).rows.find(y=>y.id===r.id);
              const view = visible.map(tr => tr.cells[side?1:2].textContent);
              check(view[0]===vote(other.local) && view[2]===vote(other.final)
                && view[3]===vote(other.truth), 'visible answer');
              check(view[1]===(other.status==='Called'?vote(other.peer):'No call'),'disclosure');
            }
            check(r.exact <= r.upper, 'bound');
            if (r.status==='Skipped') {check(r.upper < b.cut, 'skipped high vote');skipped++;}
            if (r.status==='Called') {check(r.exact >= b.cut, 'called low vote');calls++;}
            all.add(r.id+(b.positive?'+':'-'));
          }
          set('job', b.rows[0].id);
          check(nodes[0].getAttribute('aria-pressed')==='true', 'dropdown');
          check(document.documentElement.scrollWidth <= innerWidth, 'overflow');
          const plot = document.querySelector('.ranked').getBoundingClientRect();
          const detail = document.querySelector('#bounds aside').getBoundingClientRect();
          if (innerWidth > 810) check(plot.right <= detail.left && Math.abs(plot.top-detail.top) <= 1, 'column alignment');
          else check(detail.bottom <= plot.top, 'mobile stacking');
          for (const q of document.querySelectorAll('button,select')) {
            const bounds = q.getBoundingClientRect();
            check(bounds.width>=44 && bounds.height>=(matchMedia('(pointer:coarse)').matches?44:30), 'target');
          }
        }
        set('round', 1);
        set('wording', 1);
        return {count:all.size, calls, skipped};
      });
      assert.equal(counts.count,480);
      assert.equal(counts.calls,120);
      console.log(width, counts);
      if (process.argv[3] && [320,1240].includes(width)) {
        await tab.screenshot({path:process.argv[3]+'/reading-'+width+'.png'});
      }
      await tab.close();
    }
    assert.deepEqual(errors,[]);
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
