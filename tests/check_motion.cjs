// Live v8.7 acceptance test for a populated 2026 report. Uses only the local HTML and Chrome.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {resolve} = require('node:path');

const url = pathToFileURL(resolve(process.argv[2])).href;
const problems = [];
const tested = new Set();
const surfaces = new Set();

const bind = page => {
  page.on('pageerror', e => problems.push(e.message));
  page.on('console', m => { if (m.type() === 'error') problems.push(m.text().slice(0,200)); });
  page.on('request', r => { if (!/^(file|blob|data):/.test(r.url())) problems.push(r.url().slice(0,120)); });
  page.setDefaultTimeout(8000);
  return page;
};
const current = page => page.locator('.current').getAttribute('id');
const next = async (page, id) => {
  await page.keyboard.press('ArrowRight');
  assert.equal(await current(page), id);
};
const ready = page => page.waitForFunction(() => !document.querySelector('.leaving,.peeking,.closing,main[data-turn]'));

async function inspectGPU(page, expected) {
  await page.waitForSelector('#webgl-stage.live');
  const result = await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => {
    const c = document.querySelector('#webgl-stage');
    const gl = c.getContext(c.dataset.renderer);
    const program = gl.getParameter(gl.CURRENT_PROGRAM);
    const pixels = new Uint8Array(96*96*4);
    gl.readPixels(28, Math.floor(c.height * .41), 96, 96, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    const state = {};
    for (const name of ['Near','Far','Warp','Travel','Look','Fire','Hush']) {
      const loc = gl.getUniformLocation(program, 'u' + name);
      if (loc !== null) state[name] = gl.getUniform(program, loc);
    }
    resolve({
      renderer: c.dataset.renderer,
      error: gl.getError(),
      linked: gl.getProgramParameter(program, gl.LINK_STATUS),
      bright: pixels.some(px => px > 1),
      mood: c.dataset.mood,
      axis: c.dataset.axis,
      state,
    });
  })));
  assert.equal(result.renderer, expected);
  assert.equal(result.error, 0);
  assert.equal(result.linked, true);
  assert.ok(result.bright, 'GL surface has no visible pixels');
  return result;
}

// Inspect the composited screenshot, including scrims and headings.
// Two opposite filters applied to the movie alone must change a substantial
// part of its on-screen rectangle. currentTime alone cannot detect occlusion.
async function visibleFootage(page, selector) {
  const v = page.locator(selector);
  await page.waitForFunction(sel => +getComputedStyle(document.querySelector(sel)).opacity > .98, selector);
  const clip = await v.evaluate(el => {
    const a = el.getBoundingClientRect(), b = el.parentElement.getBoundingClientRect();
    const x = Math.ceil(Math.max(0, a.left, b.left)), y = Math.ceil(Math.max(0, a.top, b.top));
    return {
      x, y,
      width: Math.floor(Math.min(innerWidth, a.right, b.right) - x),
      height: Math.floor(Math.min(innerHeight, a.bottom, b.bottom) - y),
    };
  });
  assert.ok(clip.width > 80 && clip.height > 80, selector + ' movie too small');
  const frames = [];
  try {
    for (const filter of ['brightness(0)', 'brightness(0) invert(1)']) {
      await v.evaluate((el, value) => el.style.filter = value, filter);
      frames.push((await page.screenshot({clip})).toString('base64'));
    }
  } finally {
    await v.evaluate(el => el.style.removeProperty('filter'));
  }
  const ratio = await page.evaluate(async frames => {
    const samples = await Promise.all(frames.map(async data => {
      const bytes = Uint8Array.from(atob(data), ch => ch.charCodeAt(0));
      const image = await createImageBitmap(new Blob([bytes], {type: 'image/png'}));
      const ctx = new OffscreenCanvas(image.width, image.height).getContext('2d');
      ctx.drawImage(image, 0, 0);
      return ctx.getImageData(0, 0, image.width, image.height).data;
    }));
    const [a, b] = samples;
    let changed = 0;
    for (let i = 0; i < a.length; i += 4) {
      if (b[i] + b[i+1] + b[i+2] - a[i] - a[i+1] - a[i+2] > 192) changed++;
    }
    return changed * 4 / a.length;
  }, frames);
  const minimum = selector.startsWith('#clock') ? .2 : .43;
  assert.ok(ratio > minimum, selector + ' obscured, visible fraction ' + ratio);
}

async function playing(page, container, name, expected = [name]) {
  const selector = container + ' video[data-loop="' + name + '"]';
  await page.waitForFunction(sel => {
    const video = document.querySelector(sel);
    return video && !video.paused && video.readyState >= 2 && video.currentTime > .02 &&
      video.currentSrc.startsWith('blob:') && video.classList.contains('is-playing');
  }, selector);
  const v = page.locator(selector);
  const info = await v.evaluate(el => [el.dataset.loop, el.currentSrc, el.currentTime, el.videoWidth, el.videoHeight]);
  assert.equal(info[0], name);
  await page.waitForFunction(([sel, time]) => document.querySelector(sel).currentTime !== time, [selector, info[2]]);
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll('video')].filter(v => !v.paused)
    .map(v => v.dataset.loop || v.dataset.packVideo)), expected);
  if (!container.startsWith('dialog')) await ready(page);
  await visibleFootage(page, selector);
  tested.add(name);
  surfaces.add(container);
  return info[1];
}

async function wheelsAndDrags(page, slideIds) {
  const mouse = page.mouse;
  // Flip card pointer tilt, drag ownership, and A <-> B flip on #opening.
  const card = page.locator('.flip-card');
  await card.hover();
  await mouse.move(300, 291);
  await page.waitForFunction(() => parseFloat(document.querySelector('.flip-scene').style.getPropertyValue('--ry')) > .25);
  assert.ok((await inspectGPU(page, 'webgl2')).state.Look[0] > 0);
  await mouse.down();
  await mouse.move(123, 290, {steps: 5});
  await mouse.up();
  assert.equal(await current(page), 'opening');
  if (await card.getAttribute('aria-pressed') === 'true') await page.click('.flip-toggle');
  await card.click();
  assert.equal(await card.getAttribute('aria-pressed'), 'true');
  await page.click('.flip-toggle');
  assert.equal(await card.getAttribute('aria-pressed'), 'false');

  // Wheel down with a decaying inertial tail stays latched to one turn (#opening -> #numbers).
  await mouse.wheel(4, 96);
  await page.waitForSelector('#numbers.current');
  const surge = await inspectGPU(page, 'webgl2');
  assert.equal(surge.mood, 'numbers');
  assert.ok(surge.state.Warp > .01);
  for (const amount of [82, 61, 45, 23, 9, 4, 1]) await mouse.wheel(0, amount);
  await ready(page);
  assert.equal(await current(page), 'numbers');
  assert.ok(!await page.locator('.pager').evaluate(el => el.classList.contains('hint')));

  // Horizontal wheel back and forth.
  await mouse.wheel(-109, 2);
  await page.waitForSelector('#opening.current');
  await ready(page);
  await mouse.wheel(99, 0);
  await page.waitForSelector('#numbers.current');
  assert.equal((await inspectGPU(page, 'webgl2')).axis, 'x');
  await ready(page);

  // Short drag springs back; long drag commits and shows adjacent .peeking slide in 3D.
  await mouse.move(290, 403);
  await mouse.down();
  await mouse.move(265, 400, {steps: 4});
  await page.waitForSelector('.peeking');
  await page.waitForTimeout(130);
  await mouse.up();
  assert.equal(await current(page), 'numbers');
  assert.equal(await page.locator('.peeking').count(), 0);

  await mouse.move(324, 405);
  await mouse.down();
  await mouse.move(165, 408, {steps: 5});
  await page.waitForSelector('#apps.peeking');
  const pose = await page.locator('.current').evaluate(el => el.style.transform);
  assert.match(pose, /translate3d\(-/);
  assert.match(pose, /rotateY\(-/);
  await mouse.up();
  assert.equal(await current(page), 'apps');
  await playing(page, '#apps', 'crystal_vinyl');
  await ready(page);

  // Emblem hover tilt on #apps.
  await mouse.move(90, 330);
  await page.waitForFunction(() => parseFloat(document.querySelector('.emblem').style.getPropertyValue('--ry')) < -.5);

  // Touch vertical swipe forward, horizontal swipe back, and cancel snap-back.
  const nextAfterApps = slideIds[slideIds.indexOf('apps') + 1];
  const cdp = await page.context().newCDPSession(page);
  const touch = (type, x, y) => cdp.send('Input.dispatchTouchEvent', {type, touchPoints: x ? [{x, y}] : []});
  await touch('touchStart', 230, 555);
  await touch('touchMove', 230, 492);
  await touch('touchMove', 230, 299);
  await page.waitForSelector('#' + nextAfterApps + '.peeking');
  assert.match(await page.locator('.current').evaluate(el => el.style.transform), /rotateX\([1-9]/);
  await touch('touchEnd');
  assert.equal(await current(page), nextAfterApps);
  await ready(page);
  await touch('touchStart', 28, 76);
  await touch('touchMove', 115, 75);
  await touch('touchMove', 245, 75);
  await touch('touchEnd');
  assert.equal(await current(page), 'apps');
  await ready(page);
  await touch('touchStart', 250, 370);
  await touch('touchMove', 95, 380);
  await touch('touchCancel');
  assert.equal(await current(page), 'apps');
  assert.equal(await page.locator('.peeking').count(), 0);
  await cdp.detach();
}

async function reelLabels(page) {
  return page.locator('.current').evaluate(s => {
    const stats = Array.from(s.querySelectorAll('.counter')).filter(el => el.getClientRects().length);
    return stats.map(el => {
      const tray = el.querySelector('.digit-tray');
      const digits = [...(tray?.children || [])].map(cell => cell.firstChild?.textContent).join('');
      return {
        label: el.dataset.final,
        answer: el.firstElementChild.textContent,
        digits,
        rolling: tray?.querySelectorAll('.reel').length,
        animations: tray?.getAnimations({subtree: true}).length,
      };
    });
  });
}

// Seek Chrome's actual pseudo-element animation to avoid sampling races.
async function verifyHighlighter(page) {
  const samples = await page.locator('.current').evaluate(s => {
    const marks = [...s.querySelectorAll('mark.hl')].filter(m => m.getClientRects().length);
    return marks.map(mark => {
      const pen = mark.getAnimations({subtree: true}).find(a => a.animationName === 'highlight');
      if (!pen) return null;
      const {delay, duration} = pen.effect.getTiming();
      const scales = [];
      const oldTime = pen.currentTime;
      for (const t of [0, .5, 1]) {
        pen.currentTime = delay + t * duration;
        const style = getComputedStyle(mark, '::before');
        scales.push(new DOMMatrix(style.transform).a);
      }
      pen.currentTime = oldTime;
      return {delay, duration, scales, origin: getComputedStyle(mark, '::before').transformOrigin};
    });
  });
  assert.ok(samples.length > 0 && samples.length <= 3);
  for (const sample of samples) {
    assert.ok(sample && sample.delay >= 380 && sample.delay <= 800);
    assert.match(sample.origin, /^0px /);
    const [start, mid, end] = sample.scales;
    assert.ok(start === 0 && mid > 0 && mid < 1 && end === 1, JSON.stringify(sample));
  }
}

async function verifyMotion(browser) {
  const page = bind(await browser.newPage({locale: 'zh-CN', hasTouch: true, viewport: {width: 390, height: 844}}));
  await page.goto(url);
  await page.waitForSelector('dialog.ready');
  await page.waitForFunction(() => +getComputedStyle(document.querySelector('.recording')).opacity === 0);
  await playing(page, 'dialog .sky', 'hero_horizon');
  const slideIds = await page.locator('.slide').evaluateAll(els => els.map(e => e.id));
  assert.equal(slideIds[0], 'opening');
  assert.equal(slideIds.at(-1), 'share-card');
  const firstActive = await page.locator('.active-month').first().getAttribute('data-to');

  await page.click('#start');
  assert.equal(await current(page), 'opening');
  assert.equal((await inspectGPU(page, 'webgl2')).mood, 'opening');
  assert.equal(await page.locator('.pager.hint').count(), 1);

  // Confirm embedded Wrapped Display WOFF2 is actively shaping glyphs.
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('DOM.enable');
  await cdp.send('CSS.enable');
  const {root} = await cdp.send('DOM.getDocument');
  const {nodeId} = await cdp.send('DOM.querySelector', {nodeId: root.nodeId, selector: '#opening .face-title'});
  const {fonts} = await cdp.send('CSS.getPlatformFontsForNode', {nodeId});
  assert.ok(fonts.some(f => f.isCustomFont && f.familyName === 'Wrapped Display' && f.glyphCount > 0), 'expected embedded Wrapped Display on #opening');
  await cdp.detach();

  await wheelsAndDrags(page, slideIds);
  console.log('WebGL2 draws pixels. Wheel axes, inertial tail, pointer tilt, click, drag, snap and touch passed.');

  // Walk through interactive chapters (#families, #spend, #orchestration, #clock, #heatmap, #words, #mixtape, #before-active, months).
  let pos = slideIds.indexOf('apps');
  while (pos + 1 < slideIds.length) {
    const id = slideIds[++pos];
    await next(page, id);
    await ready(page);

    if (id === 'families') {
      const firstKey = page.locator('#families .fam-key').first();
      const famId = await firstKey.getAttribute('data-family');
      await firstKey.click();
      assert.equal(await page.locator('#families').getAttribute('data-fam-focus'), famId);
      assert.equal(await firstKey.getAttribute('aria-pressed'), 'true');
      await page.click('#language');
      assert.match(await page.locator('#families .fam-tip-text').innerText(), /Spotlight:/);
      await page.click('#language');
      await page.locator('#families h2').click();
      assert.equal(await page.locator('#families').getAttribute('data-fam-focus'), null);
    }

    if (id === 'orchestration' && await page.locator('#orchestration .crew-row').count()) {
      const row = page.locator('#orchestration .crew-row').first();
      await row.click();
      assert.match(await page.locator('#orchestration .crew-line').innerText(), /跨模型协作/);
      await page.click('#language');
      assert.match(await page.locator('#orchestration .crew-line').innerText(), /Teamwork:/);
      await page.click('#language');
    }

    if (id === 'clock') {
      await playing(page, '#clock', 'night_moon_sky');
    }

    if (id === 'heatmap') {
      // Hover near the right edge of .wave-canvas to verify zoom coordinate scaling reaches late year.
      const box = await page.locator('#heatmap .wave-canvas').boundingBox();
      assert.ok(box && box.width > 200);
      await page.mouse.move(box.x + box.width * 0.92, box.y + box.height * 0.5);
      await page.waitForFunction(() => /^\d{2}-\d{2}/.test(document.querySelector('#heatmap .pulse-tip')?.textContent || ''));
      const tipZh = await page.locator('#heatmap .pulse-tip').innerText();
      assert.match(tipZh, /条$/);
      await page.mouse.move(10, 10);
      const canvasZh = await page.locator('#heatmap .wave-canvas').evaluate(c => c.toDataURL());
      await page.click('#language');
      const canvasEn = await page.locator('#heatmap .wave-canvas').evaluate(c => c.toDataURL());
      assert.notEqual(canvasEn, canvasZh, 'heatmap wave-canvas axis did not redraw on language switch');
      await page.mouse.move(box.x + box.width * 0.92, box.y + box.height * 0.5);
      await page.waitForFunction(() => /msgs$/.test(document.querySelector('#heatmap .pulse-tip')?.textContent || ''));
      await page.click('#language');
    }

    if (id === 'mixtape' && await page.locator('#mixtape .mt-col').count()) {
      const col = page.locator('#mixtape .mt-col').first();
      await col.click();
      assert.ok(await page.locator('#mixtape .mt-days-tip').evaluate(el => el.classList.contains('is-live')));
      assert.match(await page.locator('#mixtape .mt-days-tip').innerText(), /轮/);
      await page.click('#language');
      assert.match(await page.locator('#mixtape .mt-days-tip').innerText(), /turns/);
      await page.click('#language');
      await page.locator('#mixtape h2').click();
    }

    if (id === 'before-active') {
      assert.ok(await page.locator('#before-active .bf-timeline li').count() > 0);
      assert.ok(await page.locator('#before-active .jump-active').count() === 1);
    }

    if (id === firstActive && await page.locator('#' + id + '[data-has-dispatch]').count()) {
      const paper = page.locator('.current .paper');
      const kpiValues = await paper.locator('.kpis .counter').evaluateAll(nodes => nodes.map(n => n.dataset.final));
      assert.ok(kpiValues.length >= 3);
      // Expand full bilingual dispatch in-place.
      await paper.locator('.issue-toggle').click();
      assert.equal(await current(page), id);
      assert.equal(await page.locator('.current.reader-page .reader-body:visible').count(), 1);
      assert.equal(await page.locator('#webgl-stage.live').count(), 0);
      await verifyHighlighter(page);
      await page.click('#language');
      assert.equal(await page.locator('html').getAttribute('lang'), 'en');
      assert.doesNotMatch(await paper.innerText(), /[\u4e00-\u9fff]{2}/);
      // Escape returns to personal month card while staying in story mode.
      await page.keyboard.press('Escape');
      assert.equal(await current(page), id);
      assert.equal(await page.locator('.current.reader-page').count(), 0);
      await page.click('#language');
      assert.equal(await page.locator('html').getAttribute('lang'), 'zh-CN');
      assert.deepEqual(await paper.locator('.kpis .counter').evaluateAll(nodes => nodes.map(n => n.dataset.final)), kpiValues);
      // Re-open and collapse via footer back button.
      await paper.locator('.issue-toggle').click();
      await paper.locator('footer .issue-toggle').click();
      assert.equal(await page.locator('.current.reader-page').count(), 0);
      await page.waitForSelector('#webgl-stage.live');
      break;
    }
  }

  // Test Panorama smooth-jump -> immediate #story race and Space key after #story blur.
  await page.click('#scroll');
  await page.click('.jumps [data-to="month-12"]');
  await page.click('#story');
  assert.equal(await current(page), 'month-12');
  await page.keyboard.press('Space');
  assert.equal(await current(page), 'share-card');
  console.log('Interactive families, heatmap zoom, mixtape bars, in-place month dispatch and jump-to-story passed.');

  // Clean full traversal: assert every visible .counter rolls a compositor digit reel + share-card pack tear + modals.
  await page.goto(url + '?skipIntro=1');
  await page.click('#story');
  const rolled = new Map();
  const labels = new Set();
  for (const id of slideIds) {
    if (id !== slideIds[0]) await next(page, id);
    if (id === 'share-card') {
      assert.equal(await page.locator('#share-card').getAttribute('data-pack'), 'sealed');
      assert.equal(await page.locator('#share-card .digit-tray').count(), 0);
      await page.click('#share-card .pack-tear-trigger');
      await page.waitForFunction(() => {
        const v = document.querySelector('#share-card video.pack-video');
        return !!v && !!v.src && !v.paused;
      });
      tested.add('card_pack_open');
      surfaces.add('#share-card:card_pack_open');
      await page.waitForFunction(() => document.querySelector('#share-card')?.dataset.pack === 'opened', {timeout: 6000});
      await page.waitForFunction(() => !document.querySelector('#share-card.unsealing'));
      // Verify .pack-mouth leaves zero stray visual bar after unseal.
      const mouthBox = await page.locator('#share-card .pack-mouth').boundingBox();
      assert.ok(!mouthBox || (mouthBox.width === 0 && mouthBox.height === 0), 'pack-mouth lingered after unseal');
    }
    const stats = await reelLabels(page);
    if (stats.length) rolled.set(id, stats.length);
    for (const {label, answer, digits, rolling, animations} of stats) {
      assert.equal(answer, label, id);
      assert.equal(digits, label, id + ' tray ' + label);
      assert.equal(rolling, label.match(/\d/g).length, id + ' reels');
      assert.equal(animations, rolling, id + ' compositor animations');
      labels.add(label);
    }
  }
  for (const id of ['numbers', 'apps', 'clock', 'heatmap', 'words', 'mixtape']) {
    if (slideIds.includes(id)) assert.ok(rolled.get(id) > 0, id + ' did not roll');
  }
  for (const id of await page.locator('.active-month').evaluateAll(els => els.map(b => b.dataset.to))) {
    assert.ok(rolled.get(id) >= 4, id + ' metrics did not roll');
  }
  assert.ok([...labels].some(s => /\d,\d{3}/.test(s)));

  // Share-card front/back Canvas 2D downloads (ZH & EN -en suffix), repack, studio & swat modals.
  assert.equal(await current(page), 'share-card');
  assert.equal(await page.locator('#next').isDisabled(), true);
  assert.equal(await page.locator('#share-card .collector-card.card-plate-mode[data-card-id]').count(), 1);
  await page.waitForFunction(() => !document.querySelector('.digit-tray'));
  assert.ok(await page.locator('.counter').evaluateAll(nodes => nodes.every(c => c.textContent === c.dataset.final)));

  const [dlFront] = await Promise.all([
    page.waitForEvent('download'),
    page.click('#share-card [data-card-download]'),
  ]);
  assert.match(dlFront.suggestedFilename(), /^ai-wrapped-.*\.png$/);
  assert.doesNotMatch(dlFront.suggestedFilename(), /-en\.png$/);

  await page.click('#share-card [data-card-flip]');
  assert.equal(await page.locator('#share-card .collector-card').getAttribute('data-flipped'), 'true');
  assert.equal(await page.locator('#share-card .cc-back').getAttribute('aria-hidden'), 'false');
  const [dlBack] = await Promise.all([
    page.waitForEvent('download'),
    page.click('#share-card [data-card-download]'),
  ]);
  assert.match(dlBack.suggestedFilename(), /^ai-wrapped-.*-back\.png$/);

  // Switch to English and verify -en suffix on download filename.
  await page.click('#language');
  const [dlBackEn] = await Promise.all([
    page.waitForEvent('download'),
    page.click('#share-card [data-card-download]'),
  ]);
  assert.match(dlBackEn.suggestedFilename(), /^ai-wrapped-.*-en-back\.png$/);
  await page.click('#language');

  // Studio modal & Swat 403 bonus arcade modal on share-card.
  if (await page.locator('#share-card [data-open-studio]').count()) {
    await page.click('#share-card [data-open-studio]');
    assert.equal(await page.locator('#studio-modal[open]').count(), 1);
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#studio-modal[open]').count(), 0);
  }
  if (await page.locator('#share-card [data-open-swat]').count()) {
    await page.click('#share-card [data-open-swat]');
    assert.equal(await page.locator('#swat-modal[open]').count(), 1);
    await page.click('#swat-modal [data-swat-start]');
    assert.equal(await page.locator('#swat-modal').getAttribute('data-playing'), 'true');
    await page.waitForFunction(() => document.querySelectorAll('#swat-modal .swat-target').length >= 3);
    const arenaBox = await page.locator('#swat-modal [data-swat-arena]').boundingBox();
    await page.mouse.move(arenaBox.x + arenaBox.width / 2, arenaBox.y + arenaBox.height / 2);
    await page.mouse.down();
    await page.mouse.up();
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#swat-modal[open]').count(), 0);
    assert.equal(await page.locator('#swat-modal').getAttribute('data-playing'), 'false');
  }

  // Repack & re-open booster pack.
  await page.click('#share-card .repack-btn');
  assert.equal(await page.locator('#share-card').getAttribute('data-pack'), 'sealed');
  assert.equal(await page.locator('#share-card .collector-card').getAttribute('data-flipped'), 'false');
  await page.click('#share-card .pack-tear-trigger');
  await page.waitForFunction(() => document.querySelector('#share-card')?.dataset.pack === 'opened', {timeout: 6000});
  await page.waitForFunction(() => !document.querySelector('#share-card.unsealing'));

  assert.ok(await page.locator('video').evaluateAll(nodes => nodes.every(v => v.paused)));
  assert.equal(tested.size, 4, 'Expected 4 distinct v8.7 videos tested, got: ' + [...tested].join(','));
  assert.equal(await page.locator('video').count(), 5, 'Expected 5 <video> elements in v8.7');
  assert.equal(await page.locator('dialog video[src]').count(), 0);
  console.log('Rolled', [...rolled.values()].reduce((a, b) => a + b, 0),
    'statistics across', rolled.size, 'slides. 4 videos (5 elements), pack tear, 3D back, EN download and modals passed.');

  // Verify prefers-reduced-motion: reduce (0 animations, 0 videos, WebGL hidden, clean dispatch & Panorama Esc).
  await page.emulateMedia({reducedMotion: 'reduce'});
  await page.waitForFunction(() => !document.querySelector('.digit-tray,.leaving,#webgl-stage.live'));
  await page.keyboard.press('ArrowLeft');
  assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
  assert.ok(await page.locator('video').evaluateAll(els => els.every(v => v.paused)));
  await page.goto(url + '?lang=en');
  await page.click('#start');
  await page.click('#scroll');
  assert.equal(await page.locator('#webgl-stage').getAttribute('data-renderer'), null);
  assert.equal(await page.locator('video[src],.digit-tray').count(), 0);
  // Test Panorama expanded month dispatch collapse via Esc even after blurring to body.
  if (await page.locator('#' + firstActive + '[data-has-dispatch]').count()) {
    await page.locator('#' + firstActive + ' .issue-toggle').click();
    assert.equal(await page.locator('#' + firstActive + '.reader-page').count(), 1);
    await page.evaluate(() => document.activeElement?.blur());
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#' + firstActive + '.reader-page').count(), 0);
  }
  await page.click('.jumps [data-to="' + firstActive + '"]');
  await page.click('#story');
  assert.equal(await current(page), firstActive);
  assert.equal(await page.locator('html').getAttribute('data-language'), 'en');
  if (await page.locator('.current[data-has-dispatch]').count()) {
    await page.click('.current .issue-toggle');
    assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
    assert.ok(await page.locator('.current mark.hl:visible').first().evaluate(el =>
      new DOMMatrix(getComputedStyle(el, '::before').transform).isIdentity));
  }
  await page.close();
  console.log('Reduced motion, bilingual full editions and blurred Panorama Escape passed.');
}

async function verifyKinetics(browser) {
  const page = bind(await browser.newPage({locale: 'zh-CN', viewport: {width: 390, height: 844}}));
  await page.goto(url + '?skipIntro=1');
  await page.click('#story');
  const checks = {
    numbers: {'.duel-you': 'openX', '.duel-ai': 'openX'},
    apps: {'.arc': 'trace', '.share-line i': 'openX'},
    families: {'.fam-stack': 'famColRise'},
    clock: {'.rhythm .trace': 'trace', '.comet': 'comet', '.beacon': 'sonar', '.tower': 'openY'},
    heatmap: {'.heatmap-svg rect': 'wave'},
    mixtape: {'.mt-bar': 'mtBarRise', '.mt-meter i': 'openX'},
  };
  const motions = new Set();
  const ids = await page.locator('.slide').evaluateAll(nodes => nodes.map(el => el.id));
  for (const id of ids.slice(1)) {
    const state = await page.evaluate(({id, checks}) => {
      const $ = sel => document.querySelector(sel);
      $('#next').click();
      const s = $('.current');
      const style = s.dataset.transition;
      const entering = s.getAnimations().find(a => a.id === style + '-enter');
      const leaving = $('.leaving')?.getAnimations().find(a => a.id === style + '-exit');
      const track = {};
      if (s.querySelector('.sparkline')) {
        checks['.sparkline .trace'] = 'trace';
        checks['.bar'] = 'openX';
        if (s.dataset.layout === 'orbital-ring') checks['.month-ring .segment'] = 'ringSegment';
        if (s.dataset.layout === 'wave-sprint') checks['.sparkline .beacon'] = 'sonar';
      }
      for (const logo of s.querySelectorAll('.brand[data-brand]')) {
        const key = logo.dataset.brand;
        const shape = document.getElementById('brand-' + key);
        track['logo-' + key] = !!shape?.querySelector('path,polygon,circle,image,text') &&
          logo.querySelector('use')?.getAttribute('href') === '#brand-' + key;
      }
      for (const [selector, anim] of Object.entries(checks)) {
        const el = s.querySelector(selector);
        if (el) track[selector] = el.getAnimations({subtree: true}).some(a => a.animationName === anim);
      }
      const effects = s.getAnimations({subtree: true}).map(a => a.effect);
      const props = [...new Set(effects.flatMap(effect => effect.getKeyframes().flatMap(k => Object.keys(k))))];
      const heat = [...s.querySelectorAll('.heatmap-svg rect')].map(r => r.getAnimations()[0]?.effect.getTiming().delay);
      return {
        id: s.id,
        style,
        turn: $('main').dataset.turn,
        duration: entering?.effect.getTiming().duration,
        enter: entering?.effect.getKeyframes().map(k => k.transform),
        exit: leaving?.effect.getKeyframes().map(k => k.transform),
        leaving: document.querySelectorAll('.leaving').length,
        track,
        props,
        heat,
      };
    }, {id, checks: Object.assign({}, checks[id] || {})});
    assert.equal(state.id, id);
    assert.equal(state.leaving, 1, id + ' left a ghost slide');
    assert.equal(state.style, state.turn);
    assert.ok(state.duration >= 460 && state.duration <= 700, id + ' turn duration ' + state.duration);
    assert.ok(state.enter?.length >= 2 && state.exit?.length >= 2, id + ' missing WAAPI turn');
    assert.equal(state.enter.at(-1), 'none', id + ' final transform');
    if (state.turn === 'warp-zoom') {
      assert.match(state.enter.join(' '), /scale\(0\.88\)/);
      assert.match(state.exit.join(' '), /scale\(1\.12\)/);
    } else if (state.turn === 'push-left') {
      assert.match(state.exit.join(' '), /translate3d\(-104%/);
    }
    if (id === 'heatmap') {
      assert.equal(state.heat.length, 365);
      assert.ok(new Set(state.heat).size > 100, 'expected a staggered diagonal wave');
    }
    if (/^month-\d\d$/.test(id)) assert.ok(state.track['.sparkline .trace'], id + ' missing daily sparkline');
    for (const [el, running] of Object.entries(state.track)) {
      assert.equal(running, true, id + ' ' + el + ' did not animate');
    }
    const allowed = ['offset', 'easing', 'composite', 'computedOffset', 'opacity', 'transform', 'strokeDashoffset'];
    assert.deepEqual(state.props.filter(k => !allowed.includes(k)), [], id + ' animates a layout property');
    motions.add(state.turn);
  }
  assert.deepEqual([...motions].sort(), ['push-left', 'warp-zoom']);
  await ready(page);

  // Rapid interruption and clean reduced-motion cancellation.
  const cancelled = await page.evaluate(() => {
    const $ = selector => document.querySelector(selector);
    $('#previous').click();
    $('#previous').click();
    $('#previous').click();
    return {id: $('.current').id, peeking: document.querySelectorAll('.peeking').length};
  });
  assert.equal(cancelled.peeking, 0);
  await page.emulateMedia({reducedMotion: 'reduce'});
  await ready(page);
  await page.waitForFunction(() => !document.getAnimations().length);
  const clean = await page.evaluate(() => {
    const $ = selector => document.querySelector(selector);
    $('#previous').click();
    return [
      document.querySelectorAll('.leaving,.peeking,.digit-tray,main[data-turn],#webgl-stage.live').length,
      document.getAnimations().length,
    ];
  });
  assert.deepEqual(clean, [0, 0]);
  await page.close();
  console.log('v8.7 push-left/warp-zoom transitions, chart entrances, compositor-only properties and cancellation passed.');
}

async function verifyFallbacks(browser) {
  for (const webgl1 of [true, false]) {
    const p = bind(await browser.newPage({viewport: {width: 390, height: 844}, locale: 'en-US'}));
    await p.addInitScript(enabled => {
      const get = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function(kind, ...args) {
        if (kind === 'webgl2' || (!enabled && kind === 'webgl')) return null;
        return get.call(this, kind, ...args);
      };
    }, webgl1);
    await p.goto(url + '?skipIntro=1');
    await p.click('#story');
    assert.equal(await p.locator('html').getAttribute('data-language'), 'zh');
    assert.doesNotMatch(await p.locator('.toolbar').innerText(), /[A-Za-z]/);
    assert.equal(await p.locator('#language').count(), 1);
    if (webgl1) await inspectGPU(p, 'webgl');
    else assert.equal(await p.locator('#webgl-stage.live').count(), 0);
    await next(p, 'numbers');
    await p.waitForSelector('#numbers .digit-tray');
    await p.close();
  }
  assert.deepEqual(problems, []);
  console.log('WebGL1, no-GPU fallback, offline policy and browser language isolation passed. Zero JS errors or external requests.');
}

(async () => {
  const browser = await chromium.launch({channel: 'chrome', headless: true});
  try {
    await verifyMotion(browser);
    await verifyKinetics(browser);
    await verifyFallbacks(browser);
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e, problems); process.exitCode = 1; });
