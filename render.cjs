const { chromium } = require('playwright-core');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const [dir, count] = process.argv.slice(2);
const alternate = {
  3: '#dx-variant',
  5: '[data-cut="80"]',
  8: '[data-source="B"]',
  9: '[data-run="no-policy"]',
  13: '[data-cut="95"]'
};

async function render() {
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    const page = await browser.newPage({viewport: {width: 1920, height: 1080}, reducedMotion: 'reduce'});
    const errors = [];
    page.on('pageerror', err => errors.push(err.message));
    await page.route(/^https?:/, route => route.abort());
    for (let n = 1; n <= Number(count); n++) {
      await page.goto(pathToFileURL(path.join(dir, `${n}.html`)).href);
      await page.evaluate(() => document.fonts.ready);
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      if (await page.locator('img').evaluateAll(images => images.some(img => !img.naturalWidth))) {
        throw Error(`Slide ${n}: missing icon`);
      }
      await page.screenshot({path: path.join(dir, `${n}.png`)});
      if (alternate[n]) {
        await page.locator(alternate[n]).click();
        await page.screenshot({path: path.join(dir, `${n}-alt.png`)});
      }
      const choices = await page.locator('[data-pick]:not([aria-pressed="true"])')
        .evaluateAll(buttons => buttons.map(b => b.dataset.pick));
      for (const [i, key] of choices.entries()) {
        await page.locator(`[data-pick="${key}"]`).click();
        const visible = await page.locator('[data-view]:visible').evaluateAll(views => views.map(v => v.dataset.view));
        if (!visible.length || visible.some(view => view !== key)) throw Error(`Slide ${n}: wrong view for ${key}`);
        await page.screenshot({path: path.join(dir, `${n}-${i}.png`)});
      }
      if (errors.length) throw Error(`Slide ${n}: ${errors.join('; ')}`);
    }
  } finally {
    await browser.close();
  }
}

render().catch(error => { console.error(error); process.exitCode = 1; });
