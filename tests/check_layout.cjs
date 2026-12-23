// Optional acceptance checks. Run with Playwright and local Chrome against a generated report.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {resolve} = require('node:path');
const report = pathToFileURL(resolve(process.argv[2])).href;

function checkPage() {
  const target = document.querySelector('.export-target');
  const issues = [];
  const within = (rect, box) => rect.left >= box.left-1 && rect.right <= box.right+1 &&
    rect.top >= box.top-1 && rect.bottom <= box.bottom+1;
  const test = slide => {
    const paper = slide.querySelector('.paper');
    const frame = slide.getBoundingClientRect();
    const content = slide.querySelector('.content');
    const textRects = [];
    const flag = msg => issues.push(slide.id + ' ' + msg);
    if (frame.width < 1 || frame.height < 1) flag('invisible');
    if (content.scrollHeight > content.clientHeight+2) flag('vertical overflow');
    const kpis = Array.from(content.querySelectorAll('.kpis span'), e => e.getBoundingClientRect().top);
    if (kpis.length && Math.max(...kpis)-Math.min(...kpis) > 1) flag('uneven KPI labels');
    for (const el of content.querySelectorAll('.tower,.matrix,.heatmap-svg,.rhythm,.calendar')) {
      if (!within(el.getBoundingClientRect(), frame)) flag('chart outside frame ' + el.tagName);
    }
    if (!within(paper.getBoundingClientRect(), frame)) flag('paper outside frame');
    for (const el of slide.querySelectorAll('article,article *')) {
      if (el.closest('[aria-hidden=true],.landscape,svg:not(.skyline,.rhythm,.heatmap-svg)')) continue;
      if (!el.getClientRects().length) continue;
      if (el.matches('.tower-number,.heatmap-svg text,.skyline text,.rhythm text')) {
        if (!within(el.getBoundingClientRect(), el.ownerSVGElement.getBoundingClientRect())) flag('chart label outside SVG');
      }
      if (el instanceof SVGElement) continue;
      // Album art is intentionally cropped to a circular portrait or a seasonal panel.
      // Still check every text fragment inside those frames below.
      if (el.clientWidth && el.scrollWidth > el.clientWidth+2 &&
          !el.matches('.string,.pulse,.filament,.light,.emblem,.season')) {
        flag('width ' + el.className);
      }
      for (const child of el.childNodes) {
        if (child.nodeType !== Node.TEXT_NODE || !child.textContent.trim()) continue;
        const range = document.createRange();
        range.selectNodeContents(child);
        for (const rect of range.getClientRects()) {
          if (rect.width < 1 || rect.height < 1) continue;
          const crop = el.closest('.season,.face,.emblem');
          if (!within(rect, frame) || (crop && !within(rect,crop.getBoundingClientRect()))) flag('text outside ' + el.className);
          for (const [other, box] of textRects) {
            if (other === el) continue;
            const dx = Math.min(rect.right,box.right)-Math.max(rect.left,box.left);
            const dy = Math.min(rect.bottom,box.bottom)-Math.max(rect.top,box.top);
            if (dx > 2 && dy > .28 * Math.min(box.height,rect.height)) {
              flag('collision ' + el.tagName + '.' + el.className + ' / ' + other.tagName + '.' + other.className);
            }
          }
          textRects.push([el, rect]);
        }
      }
    }
  };
  if (target) {
    if (document.getAnimations().length) issues.push('export has live animations');
    if (document.querySelector('dialog').open || document.querySelector('nav').offsetHeight) issues.push('overlay');
    if (document.querySelectorAll('.slide.export-target').length !== 1) issues.push('not single');
    for (const el of target.querySelectorAll('.rise')) {
      const style = getComputedStyle(el);
      if (style.opacity !== '1' || style.transform !== 'none') issues.push('pending reveal ' + el.className);
    }
    test(target);
  } else if (document.documentElement.classList.contains('story-mode')) {
    test(document.querySelector('.current'));
  } else {
    document.querySelectorAll('.slide').forEach(test);
  }
  return [...new Set(issues)];
}

async function verify(browser) {
  const p = await browser.newPage({viewport:{width:540,height:720}, hasTouch:true});
  const problems = [];
  p.on('pageerror', e => problems.push(e.message));
  p.on('request', r => { if (/^https?:/.test(r.url())) problems.push('network request'); });
  await p.goto(report+'?skipIntro=1');
  const ids = await p.locator('.slide').evaluateAll(els => els.map(e => e.id));
  assert.equal(ids.length,24);
  for (const [width,height] of [[540,720],[540,960],[1080,1440],[1080,1920],[640,480]]) {
    await p.setViewportSize({width,height});
    let passed = 0;
    for (const id of [...ids,'opening&side=B','finale&theme=red','finale&theme=green']) {
      await p.goto(report+'?card='+id);
      const faults = await p.evaluate(checkPage);
      if (faults.length) problems.push({width,height,id,faults});
      else passed++;
    }
    console.log('Export',width,height,passed+'/'+(ids.length+3));
  }
  await p.emulateMedia({reducedMotion:'reduce'});
  for (const width of [320,375,390,430,540,768,960,1440]) {
    await p.setViewportSize({width,height:850});
    await p.goto(report+'?skipIntro=1');
    // Visit every page so lazy layout, text fitting and off-screen pauses run
    // under the same conditions as a real reader navigating between months.
    await p.evaluate(async () => {
      for (const s of document.querySelectorAll('.slide')) {
        s.scrollIntoView({behavior:'instant',block:'start'});
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        if (!s.classList.contains('seen')) throw Error('Not revealed: '+s.id);
      }
    });
    const faults = await p.evaluate(checkPage);
    if (faults.length) problems.push({width,faults});
  }
  console.log('Scroll widths checked. Issues:',JSON.stringify(problems).slice(0,4500));
  for (const [width,height] of [[320,568],[390,844],[844,390],[1440,900]]) {
    await p.setViewportSize({width,height});
    await p.goto(report+'?skipIntro=1');
    await p.click('#story');
    for (const id of ids) {
      if (id !== ids[0]) await p.keyboard.press('ArrowRight');
      assert.equal(await p.locator('.current').getAttribute('id'),id);
      const faults = await p.evaluate(checkPage);
      if (faults.length) problems.push({width,height,id,faults});
    }
  }
  console.log('Story layouts checked. Issues:',JSON.stringify(problems).slice(0,4500));
  assert.deepEqual(problems,[]);
  await p.setViewportSize({width:390,height:844});
  await p.goto(report);
  await p.waitForSelector('#intro-theater.ready');
  await p.click('#start');
  const current = () => p.locator('.current').getAttribute('id');
  assert.equal(await current(),'cover');
  await p.keyboard.press('ArrowRight');
  assert.equal(await current(),'opening');
  await p.click('.flip-card');
  assert.equal(await p.locator('.flip-card').getAttribute('aria-pressed'),'true');
  await p.click('.flip-toggle');
  assert.equal(await p.locator('.flip-card').getAttribute('aria-pressed'),'false');
  await p.keyboard.press('ArrowDown');
  assert.equal(await current(),'numbers');
  assert.deepEqual(await p.locator('.counter').evaluateAll(els=>els.map(c=>c.textContent===c.dataset.final)),[true,true,true,true]);
  await p.keyboard.press('ArrowUp');
  await p.keyboard.press('ArrowLeft');
  assert.equal(await current(),'cover');
  await p.keyboard.press('Space');
  assert.equal(await current(),'opening');
  const cdp = await p.context().newCDPSession(p);
  for (const [type, x] of [['touchStart',325],['touchMove',260],['touchMove',92],['touchEnd',0]]) {
    await cdp.send('Input.dispatchTouchEvent',{type,touchPoints:x?[{x,y:430}]:[]});
  }
  assert.equal(await current(),'numbers');
  await p.keyboard.press('ArrowDown');
  await p.keyboard.press('ArrowDown');
  await p.click('.string[data-to="month-10"]');
  assert.equal(await current(),'month-10');
  await p.click('#scroll');
  assert.equal(await p.locator('.jumps [aria-current]').getAttribute('data-to'),'month-10');
  await p.click('.jumps [data-to="month-12"]');
  await p.click('#story');
  assert.equal(await current(),'month-12');
  for (let i=0;i<3;i++) await p.keyboard.press('ArrowRight');
  assert.equal(await current(),'finale');
  await p.click('[data-theme=green]');
  assert.equal(await p.locator('#finale').getAttribute('data-swatch'),'green');
  await p.click('#replay');
  await p.click('#panorama');
  assert.equal(await p.locator('.jumps [aria-current]').getAttribute('data-to'),'month-01');
  await p.emulateMedia({reducedMotion:'no-preference'});
  await p.click('#replay');
  await p.click('#skip');
  assert.equal(await p.locator('dialog').isVisible(),false);
  await p.setViewportSize({width:1440,height:900});
  await p.goto(report+'?skipIntro=1');
  await p.click('.jumps [data-to="month-10"]');
  await p.waitForFunction(() => Math.abs(document.getElementById('month-10').getBoundingClientRect().top -
    document.querySelector('nav').getBoundingClientRect().bottom) < 2);
  await p.waitForFunction(() => document.querySelector('.jumps [aria-current]')?.dataset.to === 'month-10');
  await p.click('#story');
  assert.equal(await current(),'month-10');
  await p.setViewportSize({width:390,height:844});
  await p.goto(report);
  await p.waitForSelector('#intro-theater.ready');
  assert.equal(await p.locator('#percent').textContent(),'100%');
  await p.click('#start');
  await p.keyboard.press('ArrowRight');
  await p.keyboard.press('ArrowRight');
  await p.waitForSelector('.counter .digit-tray');
  const properties = await p.evaluate(() => [...new Set(document.getAnimations().flatMap(a =>
    a.effect.getKeyframes().flatMap(k => Object.keys(k))))]);
  assert.deepEqual(properties.filter(k => !['offset','computedOffset','easing','composite','opacity','transform'].includes(k)),[]);
  await p.waitForFunction(()=>!document.querySelector('.counter .digit-tray'));
  assert.ok(await p.locator('.counter').evaluateAll(els => els.every(c => c.textContent === c.dataset.final)));
  for (let i=2;i<8;i++) await p.keyboard.press('ArrowRight');
  assert.equal(await current(),'words');
  await p.waitForFunction(()=>!document.querySelector('.leaving'));
  assert.equal(await p.locator('.slide:visible').count(),1);
  assert.deepEqual(problems,[]);
  console.log('Intro, replay, motion, keyboard, swipe, flip, month jumps, themes and offline check passed.');
}

// Deterministic frame times check duration and easing independently of the
// display attached to the test machine. This is not a hardware FPS measurement.
async function checkTiming(browser) {
  const p = await browser.newPage({viewport:{width:390,height:844}, reducedMotion:'no-preference'});
  await p.addInitScript(() => {
    let time = 0, serial = 0;
    const tasks = new Map();
    performance.now = () => time;
    window.requestAnimationFrame = cb => { tasks.set(++serial,cb); return serial; };
    window.cancelAnimationFrame = key => tasks.delete(key);
    window.frameAt = ms => {
      time = ms;
      const queue = Array.from(tasks.values());
      tasks.clear();
      queue.forEach(cb => cb(ms));
    };
  });
  for (const hz of [60,120]) {
    await p.goto(report);
    const result = await p.evaluate(hz => {
      const $ = selector => document.querySelector(selector);
      let halfway, readyAt, settledAt;
      for (let i=1; i<=hz*2; i++) {
        const time = i*1000/hz;
        window.frameAt(time);
        if (time === 850) halfway = $('.tape i').style.transform;
        if ($('dialog.ready')) { readyAt = time; break; }
      }
      $('#start').click();
      $('#next').click();
      $('#next').click();
      const rolling = !!$('.counter .digit-tray');
      for (let i=1; i<=hz*2; i++) {
        const elapsed = i*1000/hz;
        window.frameAt(readyAt+elapsed);
        if (!$('.counter .digit-tray')) { settledAt = elapsed; break; }
      }
      return {readyAt, halfway, rolling, settledAt};
    }, hz);
    assert.equal(result.halfway,'scaleX(0.875)');
    assert.equal(result.readyAt,1700);
    assert.ok(result.rolling && result.settledAt >= 1380 && result.settledAt < 1380+1000/hz);
  }
  await p.close();
  console.log('Intro and counters checked with simulated 60 Hz and 120 Hz timestamps.');
}

(async () => {
  const browser = await chromium.launch({channel:'chrome', headless:true});
  try { await verify(browser); await checkTiming(browser); } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
