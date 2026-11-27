/* Windows Edge ROI table, exact-value interaction and visual regression. */
const fs = require('fs'), path = require('path'), assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const { default: AxeBuilder } = require(process.env.AXE_MODULE || '@axe-core/playwright');
const root = path.resolve(__dirname, '..'), out = path.resolve(process.argv[2]);
const rows = JSON.parse(fs.readFileSync(path.join(root, 'docs/financial_roi_option_c_verification.json'))).financial.rows;

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const context = await browser.newContext({ reducedMotion: 'reduce', hasTouch: true });
  const errors = [], results = [];
  await context.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.hostname !== 'roi.local') return route.abort();
    const file = url.pathname.startsWith('/static/') ? path.join(root, 'app', url.pathname)
      : path.join(out, url.pathname + '.html');
    await route.fulfill({ path: file });
  });
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(error.message));
  async function visit(name) {
    await page.goto('http://roi.local/' + name, { waitUntil: 'networkidle' });
    await page.evaluate(() => document.fonts.ready);
  }
  async function capturePixels(selector, filename) {
    const element = page.locator(selector);
    await element.scrollIntoViewIfNeeded();
    // Compare components at the same fixed origin/width: adding the ROI section
    // changes their document positions and otherwise alters text rasterisation.
    const oldStyle = await element.getAttribute('style');
    await element.evaluate(e => {
      const r = e.getBoundingClientRect();
      Object.assign(e.style, { position: 'fixed', top: '0', left: '0', margin: '0',
        width: `${r.width}px`, zIndex: '500', backgroundColor: '#101112' });
    });
    const bounds = await element.boundingBox();
    // Exclude a fractional bottom pixel that can include the different content
    // behind this isolated component; all complete component pixels are checked.
    const result = await page.screenshot({ ...(filename ? { path: path.join(out, filename) } : {}),
      clip: { x: 0, y: 0, width: Math.floor(bounds.width), height: Math.floor(bounds.height) } });
    await element.evaluate((e, style) => style === null ? e.removeAttribute('style') : e.setAttribute('style', style), oldStyle);
    return result;
  }
  try {
    for (const width of [1440, 768, 390, 320]) {
      await page.setViewportSize({ width, height: 1000 });
      await visit('financial-before-roi');
      const unchanged = {};
      for (const selector of ['.report-controls', '.financial-summary', '.report-chart-block', '.financial-coverage']) {
        unchanged[selector] = await capturePixels(selector, selector.slice(1) + '-roi-before-' + width + '.png');
      }
      await page.locator('.report-table-block').filter({ hasText: 'Matched-film amounts (USD) and ratios' })
        .screenshot({ path: path.join(out, 'roi-before-' + width + '.png') });
      await visit('financial');
      for (const [selector, pixels] of Object.entries(unchanged)) {
        assert((await capturePixels(selector, selector.slice(1) + '-roi-after-' + width + '.png')).equals(pixels), selector + ' unchanged ' + width);
      }
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      assert.deepEqual(await page.locator('.roi-table thead th').allTextContents(),
        ['Release year', 'Median ROI', 'Mean ROI', 'Shared contributing films']);
      const cells = await page.locator('.roi-table tbody tr').evaluateAll(trs => trs.map(tr => Array.from(tr.cells).map(c => c.innerText)));
      assert.deepEqual(cells, [['2018', '53.85%', '19,541.29%', '485'], ['2019', '33.33%', '573,290.10%', '412'],
        ['2020', '0.00%', '29,891,654.63%', '339']]);
      const exact = await page.locator('.roi-table tbody tr').evaluateAll(trs => trs.map(tr => Array.from(tr.querySelectorAll('.exact-value')).slice(0,2).map(b => b.dataset.exact)));
      assert.deepEqual(exact, rows.map(r => [r.median_reported_roi_ratio, r.avg_reported_roi_ratio]));
      assert(await page.locator('.roi-median').last().evaluate(e => Number.parseFloat(getComputedStyle(e).fontSize) >
        Number.parseFloat(getComputedStyle(e.nextElementSibling).fontSize)));
      const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
      assert.deepEqual(axe.violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })), []);
      await page.locator('.financial-roi').screenshot({ path: path.join(out, 'roi-after-' + width + '.png') });
      const button = page.locator('.roi-median .exact-value').first();
      await button.scrollIntoViewIfNeeded();
      await button.hover();
      assert(await page.locator('#exact-value-tooltip').isVisible());
      const expected = await button.getAttribute('data-tip');
      assert.equal(await page.locator('#exact-value-tooltip').innerText(), expected);
      assert(expected.startsWith('Exact ROI: 53.84615384615385'));
      await page.keyboard.press('Escape');
      await page.mouse.move(0, 0);
      await page.locator('.financial-roi [role="region"]').focus();
      await page.keyboard.press('Tab');
      assert.equal(await button.evaluate(e => document.activeElement === e), true);
      assert.equal(await button.getAttribute('aria-describedby'), 'exact-value-tooltip');
      await page.keyboard.press('Escape');
      await button.tap();
      assert(await page.locator('#exact-value-tooltip').isVisible());
      const bounds = await page.locator('#exact-value-tooltip').boundingBox();
      assert(bounds.x >= 0 && bounds.x + bounds.width <= width);
      await button.tap();
      assert(await page.locator('#exact-value-tooltip').isHidden());
      await button.blur();
      results.push({ width, exactValues: true, accessible: true, mouseKeyboardTouch: true,
        unchangedSummaryChartCoverageAndControls: true });
      console.log('Passed ROI data, visual and interaction checks:', width);
    }
    for (const name of ['financial-single', 'financial-short', 'financial-unknown', 'financial-zero', 'financial-large-safe']) {
      await visit(name);
      const cells = await page.locator('.roi-table tbody tr').evaluateAll(trs => trs.map(tr => Array.from(tr.cells).map(c => c.innerText)));
      if (['financial-unknown', 'financial-zero'].includes(name)) {
        assert.deepEqual(cells[0].slice(1), ['Not available', 'Not available', '0']);
      }
      if (name === 'financial-large-safe') assert.deepEqual(cells[0].slice(1), ['0.00%', '0.00%', '1']);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    }
    await visit('financial-empty');
    assert.equal(await page.locator('.roi-table').count(), 0);
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    await visit('financial');
    assert.equal(await page.evaluate(() => Chart.getChart('release-chart').options.animation.duration), 600);
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(out, 'roi-browser-verification.json'), JSON.stringify({ browser: 'Windows Edge', results,
      missingZeroEmptyAndShortRanges: true, normalAnimationPreserved: true, errors }, null, 2));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
