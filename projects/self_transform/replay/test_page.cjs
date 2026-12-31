// Offline browser check. Run from a folder where Node can find playwright: NODE_PATH=<node_modules> node test_page.cjs [folder for pictures]
const assert = require('node:assert'), path = require('node:path'), { pathToFileURL } = require('node:url'), { chromium } = require('playwright');
const texts = require('./texts.json');
(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true }), page = await (await browser.newContext({ offline: true })).newPage(), errors = [], asked = [];
  page.on('pageerror', e => errors.push(String(e))); page.on('request', r => { if (!r.url().startsWith('file:')) asked.push(r.url()); });
  await page.goto(pathToFileURL(path.join(__dirname, 'replay.html')).href);
  const names = await page.locator('#pick option').allInnerTexts();
  assert.deepEqual([...names].sort(), Object.keys(texts.base).sort());
  const text = s => page.locator(s).textContent(), start = await page.locator('#s0').getAttribute('title');
  for (const name of names) {
    await page.locator('#pick').selectOption({ label: name });
    for (const i of [0, 1, 2, 3]) {
      await page.locator(`#steps button[data-i="${i}"]`).click();
      assert.equal(await page.locator('#steps button[aria-pressed=true]').count(), 1);
      if (i === 0) assert.equal(await text('#answer'), texts.base[name]);
      if (i === 2) assert.equal(await text('#answer'), texts.sibling[name]);
      const now = await page.locator('#s1').getAttribute('title');
      assert.equal(now.length, 64); assert.equal(now === start, i === 0 || i === 3);
      assert.ok((await text('#match')).startsWith(now === start ? 'Same as' : 'Different from'));
    }
  }
  assert.equal(await page.locator('#methods tbody tr').count(), 14);
  assert.equal(await page.locator('#stored tbody tr').count(), 4);
  assert.equal(await page.locator('#loops tbody tr').count(), 6);
  for (const width of [1100, 390]) {
    await page.setViewportSize({ width, height: 900 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'sideways scroll at ' + width);
    if (process.argv[2]) { await page.locator('#steps button[data-i="2"]').click(); await page.screenshot({ path: path.join(process.argv[2], `replay-${width}.png`), fullPage: true }); }
  }
  assert.deepEqual([errors, asked], [[], []]);
  await browser.close();
  console.log(JSON.stringify({ functions: names.length, steps: 4, widths: 2, outside_requests: 0, page_errors: 0 }));
})().catch(e => { console.error(e); process.exit(1); });
