/* Windows Edge/offline flag checks and unchanged financial/language screenshots. */
const fs = require('fs'), path = require('path'), assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const { default: AxeBuilder } = require(process.env.AXE_MODULE || '@axe-core/playwright');
const root = path.resolve(__dirname, '..'), out = path.resolve(process.argv[2]);

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const context = await browser.newContext({ reducedMotion: 'reduce', hasTouch: true });
  let before = false, missing = false;
  const requests = [], errors = [], checks = [];
  await context.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.hostname !== 'flags.local') return route.abort();
    requests.push(url.pathname);
    if (missing && url.pathname.startsWith('/static/flags/')) return route.abort();
    const file = before && url.pathname.endsWith('/analytics_counts.js')
      ? path.join(root, 'tests/fixtures/analytics_counts_before_flags.js')
      : url.pathname.startsWith('/static/') ? path.join(root, 'app', url.pathname)
      : path.join(out, url.pathname + '.html');
    if (before && !url.pathname.startsWith('/static/')) {
      return route.fulfill({ contentType: 'text/html', body: fs.readFileSync(file, 'utf8').replace(/<img class="country-flag"[^>]*>/g, '') });
    }
    await route.fulfill({ path: file });
  });
  const page = await context.newPage();
  page.on('pageerror', e => errors.push(e.message));
  async function visit(name) {
    await page.goto('http://flags.local/' + name, { waitUntil: 'networkidle' });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForFunction(() => window.Chart && Chart.getChart('release-chart'));
  }
  try {
    for (const width of [1440, 768, 390, 320]) {
      await page.setViewportSize({ width, height: 1000 });
      before = true; await visit('country');
      const oldData = await page.evaluate(() => JSON.parse(document.getElementById('release-series').textContent));
      const oldText = await page.locator('.analytics-table').innerText();
      const controls = await page.locator('.report-controls').screenshot();
      const oldChart = await page.locator('.report-chart-block').screenshot({ path: path.join(out, 'country-before-' + width + '.png') });
      before = false; await visit('country');
      assert.deepEqual(await page.evaluate(() => JSON.parse(document.getElementById('release-series').textContent)), oldData);
      assert.equal(await page.locator('.analytics-table').innerText(), oldText);
      assert.deepEqual(await page.locator('.report-controls').screenshot(), controls);
      assert.equal(await page.evaluate(() => Chart.getChart('release-chart').config.type), 'bar');
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      const assets = await page.evaluate(() => JSON.parse(document.getElementById('country-flag-assets').textContent));
      assert.deepEqual(assets, ['us', 'jp', 'fr', 'de', 'gb'].map(code => '/static/flags/' + code + '.svg'));
      const images = await page.locator('img.country-flag').evaluateAll(imgs => imgs.map(img => ({
        loaded: img.complete && img.naturalWidth > 0, alt: img.alt,
        width: img.getBoundingClientRect().width, height: img.getBoundingClientRect().height
      })));
      assert.equal(images.length, 5);
      assert(images.every(img => img.loaded && img.alt === '' && img.width === 24 && img.height === 18));
      const geometry = await page.evaluate(() => {
        const c = Chart.getChart('release-chart');
        return { width: c.chartArea.width, height: c.chartArea.height, rows: c.scales.y.ticks.length, animation: c.options.animation };
      });
      assert(geometry.width > 80 && geometry.height > 200);
      assert.equal(geometry.rows, 5);
      assert.equal(geometry.animation, false);
      const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
      assert.deepEqual(axe.violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })), []);
      const chart = await page.locator('.report-chart-block').screenshot({ path: path.join(out, 'country-after-' + width + '.png') });
      assert.notDeepEqual(chart, oldChart);
      await page.locator('.analytics-table').screenshot({ path: path.join(out, 'country-table-' + width + '.png') });
      await page.locator('#release-chart').scrollIntoViewIfNeeded();
      const point = await page.evaluate(() => {
        const c = Chart.getChart('release-chart'), p = c.getDatasetMeta(0).data[0].getCenterPoint(), r = c.canvas.getBoundingClientRect();
        return { x: r.left + p.x, y: r.top + p.y };
      });
      for (const touch of [false, true]) {
        if (touch) await page.touchscreen.tap(point.x, point.y); else await page.mouse.move(point.x, point.y);
        await page.waitForFunction(() => Chart.getChart('release-chart').tooltip.opacity > 0);
        const tooltip = await page.evaluate(() => { const t = Chart.getChart('release-chart').tooltip; return [...t.title, ...t.body.flatMap(b => b.lines)].join(' ').replace(/\s+/g, ' '); });
        assert(tooltip.includes('United States of America') && tooltip.includes('205,883'), tooltip);
      }
      await page.locator('.report-chart-toolbar a').focus(); await page.keyboard.press('Enter'); await page.keyboard.press('Tab');
      assert.equal(await page.locator('.analytics-table').evaluate(e => document.activeElement === e), true);
      checks.push({ width, countryValuesAndSortingUnchanged: true, fiveLocalFlags: true, accessible: true });
      for (const name of ['language', 'financial']) {
        requests.length = 0;
        before = true; await visit(name);
        const old = await page.locator('.report-chart-block').screenshot();
        before = false; await visit(name);
        assert.deepEqual(await page.locator('.report-chart-block').screenshot(), old, name + ' unchanged pixels');
        assert(!requests.some(url => url.startsWith('/static/flags/')), name + ' no country flags');
      }
      console.log('Passed country flags and unchanged language/financial charts:', width);
    }
    for (const name of ['country', 'country-unsupported']) {
      missing = name === 'country'; await visit(name);
      assert.equal(await page.locator('img.country-flag').count(), 0);
      assert(await page.locator('#chart-panel').isVisible());
      assert.equal(await page.evaluate(() => Chart.getChart('release-chart').data.datasets[0].data[0]), 205883);
      assert(await page.locator('.analytics-table').innerText());
    }
    missing = false;
    await page.emulateMedia({ reducedMotion: 'no-preference' }); await visit('country');
    assert.equal(await page.evaluate(() => Chart.getChart('release-chart').options.animation.duration), 600);
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(out, 'flag-verification.json'), JSON.stringify({ browser: 'Windows Edge', checks,
      unsupportedAndMissingAssetFallback: true, originalAnimationsPreserved: true, errors }, null, 2));
    console.log('Passed unsupported IDs, missing SVGs and normal motion.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
