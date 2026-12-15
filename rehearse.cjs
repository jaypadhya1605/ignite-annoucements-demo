// Run against a local presenter. Azure requests require an explicit --live.
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');

const url = new URL(process.argv[2]);
assert.equal(url.protocol, 'http:');
assert.equal(url.hostname, '127.0.0.1');
const base = url.origin;
const live = process.argv.includes('--live');

async function rehearse(page) {
  const errors = [];
  const requests = [];
  page.setDefaultTimeout(10000);
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', req => {
    if (req.method() === 'POST') requests.push(new URL(req.url()).pathname);
  });
  await page.route(/^https?:/, route => {
    const target = new URL(route.request().url());
    if (target.origin === base) return route.continue();
    errors.push(`Unexpected browser request to ${target.hostname}`);
    return route.abort();
  });
  const click = selector => page.locator(selector).click();
  const text = selector => page.locator(selector).innerText();
  async function visit(n, replay = true) {
    await page.goto(`${base}/${n}${replay ? '?replay' : ''}`);
    assert.equal(await page.locator('#presenter select').inputValue(), String(n));
    assert.equal(await page.evaluate(() => typeof window.runFoundry), replay ? 'undefined' : 'function',
      'Live rehearsal needs a configured presenter.');
  }
  async function checkLayout(n) {
    const problems = await page.evaluate(() => {
      const frame = document.querySelector('.slide-frame').getBoundingClientRect();
      const issues = [];
      for (const box of document.querySelectorAll('.reveal,.panel,.box,.toolbar,.reply,.actions,button,.tag')) {
        const r = box.getBoundingClientRect();
        if (!r.height) continue;
        if (r.left < frame.left - 2 || r.right > frame.right + 2 || r.top < frame.top - 2 ||
            r.bottom > frame.bottom + 2 || box.scrollWidth > box.clientWidth + 3 ||
            box.scrollHeight > box.clientHeight + 3) issues.push(box.id || box.className);
      }
      if (Array.from(document.images).some(img => !img.naturalWidth)) issues.push('missing icon');
      return issues;
    });
    assert.deepEqual(problems, [], `Slide ${n}: ${problems.join(', ')}`);
  }

  await visit(1);
  await page.keyboard.press('ArrowRight');
  await page.waitForURL(`${base}/2?replay`);
  await page.keyboard.press('End');
  await page.waitForURL(`${base}/13?replay`);
  await page.keyboard.press('Home');
  await page.waitForURL(`${base}/1?replay`);
  await page.locator('#presenter select').selectOption('7');
  await page.waitForURL(`${base}/7?replay`);
  await click('#play');
  await page.waitForFunction(() => document.querySelector('audio').ended, null, {timeout: 15000});
  assert.ok(await page.locator('audio').evaluate(a => a.currentTime > 6 && !a.error));

  for (let n = 1; n <= 13; n++) {
    await visit(n);
    await checkLayout(n);
    if (n >= 5) {
      await page.locator('[data-run]').first().click();
      assert.equal(await text('.mode'), 'Recorded example');
    }
    if (n === 2) {
      for (const model of ['think', 'code', 'image', 'decision']) {
        await click(`[data-model="${model}"]`);
        await checkLayout(n);
      }
      assert.match(await text('#mx-detail'), /Decision/);
    } else if (n === 3) {
      await click('#dx-run');
      assert.match(await text('#dx-typed'), /91\.00%/);
      assert.match(await text('#dx-action'), /Claims/);
      await click('#dx-variant');
      assert.equal(await text('#dx-action'), 'Ask for details');
    } else if (n === 4) {
      await click('[data-dev="scale"]');
      await click('[data-scope="us"]');
      assert.match(await text('#hours'), /32/);
      assert.match(await text('#quota'), /0 H100/);
    } else if (n === 5) {
      await click('[data-cut="80"]');
      assert.equal(await text('#destination'), 'Claims');
    } else if (n === 6) {
      assert.equal(await text('#model0'), await text('#model1'));
    } else if (n === 7) {
      assert.match(await text('#transcript'), /digital card/);
    } else if (n === 8) {
      await click('[data-source="B"]');
      assert.match(await text('.box.selected'), /after mailing/);
    } else if (n === 9) {
      assert.match(await text('#draft'), /\[A\].*\[B\]/s);
      await click('[data-run="no-policy"]');
      assert.match(await text('#draft'), /verify/);
    } else if (n === 10) {
      assert.equal(await text('#count1'), '0 of 2 sources');
      assert.equal(await text('#count2'), '2 of 2 sources');
    } else if (n === 11) {
      assert.equal(await text('#callResult'), 'Passed');
      await click('[data-step="2"]');
      assert.equal(await text('#stage'), 'Agent Optimizer');
    } else if (n === 12) {
      assert.equal(await text('#totalExamples'), '12 examples');
      await click('[data-step="2"]');
      assert.equal(await text('#stage'), 'License model weights');
    } else if (n === 13) {
      assert.deepEqual(await page.locator('#summary80 strong').allTextContents(), ['1', '1']);
      await click('[data-cut="95"]');
      assert.deepEqual(await page.locator('#summary95 strong').allTextContents(), ['0', '2']);
      assert.equal(await text('#cases tr:nth-child(3) td:last-child'), 'Staff review');
    }
    await checkLayout(n);
  }
  assert.deepEqual(requests, []);
  assert.deepEqual(errors, []);
  console.log('Replay: 13 slides, navigation, audio and interactions passed without live requests.');
  if (!live) return;

  async function run(selector, route) {
    const [response] = await Promise.all([
      page.waitForResponse(r => r.url() === `${base}/${route}` && r.request().method() === 'POST',
        {timeout: 150000}), click(selector)
    ]);
    const result = await response.json();
    assert.ok(response.ok(), `${route}: ${result.error}`);
    await page.waitForFunction(s => !document.querySelector(s).disabled, selector);
    return result;
  }
  await visit(3, false);
  for (const key of ['paper', 'card', 'letter']) {
    await click(`[data-case="${key}"]`);
    const score = await run('#dx-run', `route/${key}`);
    assert.ok((await text('#dx-typed')).includes((100 * score.probabilities[score.choice]).toFixed(2) + '%'));
  }
  const claim = await page.evaluate(() => window.runFoundry('route/claim'));
  assert.ok(['card', 'claim', 'review'].includes(claim.choice));
  await visit(4, false);
  const quota = await run('#refresh', 'quota');
  assert.ok((await text('#quota')).includes(`${quota.global} H100`));
  for (let n = 5; n <= 13; n++) {
    await visit(n, false);
    for (const route of await page.locator('[data-run]').evaluateAll(nodes => nodes.map(b => b.dataset.run))) {
      await run(`[data-run="${route}"]`, route);
      assert.equal(await text('.mode'), n === 11 ? 'Read from Foundry' : 'Live result');
      await checkLayout(n);
    }
  }
  assert.equal(requests.length, 15);
  assert.deepEqual(errors, []);
  console.log('Live: all 15 presenter requests completed. Review generated answers before presenting.');
}

async function main() {
  const browser = await chromium.launch({channel: 'msedge'});
  try {
    await rehearse(await browser.newPage({viewport: {width: 1366, height: 768}, reducedMotion: 'reduce'}));
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
