// Contract test for the repository's offline viewer. The file is the only permitted request.
'use strict';
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {resolve} = require('node:path');
const {chromium} = require('playwright');

(async () => {
  const url = pathToFileURL(resolve(process.argv[2])).href;
  const browser = await chromium.launch({args:['--disable-gpu']});
  try {
    const tab = await browser.newPage({offline:true});
    const errors = [];
    tab.on('pageerror', e => errors.push(e.message));
    tab.on('request', r => { if (r.url() !== url) errors.push(r.url()); });
    await tab.goto(url);
    await tab.getByLabel('Consultation rule').selectOption('A');
    await tab.getByLabel('Adoption rule').selectOption('always');
    for (const width of [320, 390, 720, 900, 1240]) {
      await tab.setViewportSize({width, height:900});
      await tab.emulateMedia({colorScheme:width === 720 ? 'dark' : 'light'});
      const result = await tab.evaluate(full => {
        const $ = k => document.getElementById(k);
        const rows = JSON.parse($('inkling-records').textContent).rows;
        const expect = (ok, name) => {if (!ok) throw new Error(name);};
        const set = (k, value) => {
          $(k).value = value;
          $(k).dispatchEvent(new Event('change'));
        };
        const layout = () => {
          expect(document.documentElement.scrollWidth <= innerWidth, 'horizontal overflow');
          for (const control of document.querySelectorAll('select,button')) {
            const {width, height} = control.getBoundingClientRect();
            expect(width >= 43 && height >= 43, 'control size');
          }
        };
        let variants = 0;
        for (const m of [...$('signal').options].map(o => o.value)) {
          for (const mode of ['gated', 'always']) {
            set('signal', m);
            set('mode', mode);
            const ids = new Set();
            let correct = 0;
            for (const btn of [...$('outcomes').querySelectorAll('button')]) {
              btn.click();
              expect(btn.getAttribute('aria-pressed') === 'true', 'selected outcome');
              const options = [...$('record').options].map(o => o.value);
              expect(options.length === Math.abs(Number(btn.textContent)), 'bucket size');
              for (const key of options) {
                expect(!ids.has(key), 'duplicate ID');
                ids.add(key);
                const r = rows.find(q => q.id === key);
                const asked = r.selected[m];
                const took = asked && (mode === 'always' || r.adopt[m]);
                correct += Number((took ? r.peer : r.local) === r.truth);
                const kind = r.local === r.peer ? (r.local === r.truth ? 3 : 2)
                  : (r.local === r.truth ? 1 : 0);
                expect(Number(btn.value) === kind * 3 + (took ? 2 : asked ? 1 : 0), 'wrong outcome');
                if (full || key === options[0]) {
                  set('record', key);
                  expect($('rule').textContent === r.question && $('item').textContent === r.item,
                    'different item');
                  expect($('votes').textContent.endsWith(r.truth ? 'Yes' : 'No'), 'wrong reference');
                  expect($('ranking').textContent.includes('No call') === !asked, 'call status');
                }
              }
              layout();
            }
            expect(ids.size === rows.length && $('total').textContent === correct + '/' +
              rows.length + ' correct', 'coverage or score');
            variants++;
          }
        }
        return [variants, rows.length];
      }, width === 390);
      assert.equal(result[0], 20);
      console.log(width, 'px', ...result);
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch(e => {console.error(e); process.exitCode = 1;});
