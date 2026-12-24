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
    if (content.scrollWidth > content.clientWidth+2) flag('horizontal overflow');
    const clipping = slide.querySelector('.news-strip,.reader-bar');
    if (clipping) {
      const date = slide.querySelector('.press-date');
      const marks = [...slide.querySelectorAll('mark.hl')].filter(el=>el.getClientRects().length);
      if (date && (!within(date.getBoundingClientRect(), frame) || date.getBoundingClientRect().width < 1))
        flag('missing date or date outside frame');
      if (slide.querySelector('.reader-body,.news-strip .issue-toggle')) {
        if (!/^2026\.\d\d\.\d\d(–\d\d)?$/.test(date?.textContent)) flag('missing issue date');
        if (!marks.length || marks.length>2) flag('missing or excessive highlights');
        if (parseFloat(getComputedStyle(slide.querySelector('article')).fontSize) < 12) flag('type too small');
      }
      if (slide.querySelector('.reader-body') && /^month-0[1-6]$/.test(slide.id)) {
        const photos = [...slide.querySelectorAll('.news-hero')].filter(el=>el.getClientRects().length);
        if (photos.length !== 1 || photos[0].dataset.photo !== slide.id.slice(-2)) flag('wrong article photo');
        for (const el of photos) {
          const photo = el.getBoundingClientRect(), style = getComputedStyle(el,'::before');
          if (!within(photo,content.getBoundingClientRect()) || photo.height < frame.height*.14 ||
              !style.backgroundImage.includes('data:image/jpeg;base64,')) flag('missing or clipped article photo');
          if (style.animationName !== 'none' || style.transform !== 'none') flag('moving article photo');
          for (const line of content.querySelectorAll('h2,h3,p,.reader-meta')) {
            const box = line.getBoundingClientRect();
            if (Math.min(photo.right,box.right) - Math.max(photo.left,box.left) > 1 &&
                Math.min(photo.bottom,box.bottom) - Math.max(photo.top,box.top) > 1) flag('photo overlaps text');
          }
        }
      }
      for (const mark of marks) {
        const ink = getComputedStyle(mark), pen = getComputedStyle(mark,'::before');
        if (pen.backgroundColor!=='rgb(255, 232, 84)' || ink.color!=='rgb(15, 23, 42)' ||
            !new DOMMatrix(pen.transform).isIdentity || pen.animationName!=='none') flag('unfinished highlighter');
        if (!within(mark.getBoundingClientRect(),frame)) flag('clipped highlighter');
        if (mark.closest('[data-edition]').dataset.edition!==document.documentElement.dataset.language)
          flag('wrong translation');
      }
    }
    const kpis = Array.from(content.querySelectorAll('.kpis div > span'), el => ({
      item:el.parentElement.getBoundingClientRect(), label:el.getBoundingClientRect()
    }));
    for (const a of kpis) for (const b of kpis) {
      // A multi-row poster can have one figure spanning several rows. Compare
      // only labels sharing a row, leaving all text in the collision pass.
      if (Math.abs(a.item.bottom-b.item.bottom)<1 && Math.abs(a.item.height-b.item.height)<1 &&
          Math.abs(a.label.top-b.label.top)>1) flag('uneven KPI labels');
    }
    for (const el of content.querySelectorAll('.tower,.matrix,.heatmap-svg,.rhythm,.calendar,.radar,.orbit,.sparkline,.share-line,.month-ring,.month-scene,.reader-hero,.reader-duo')) {
      if (!el.getClientRects().length) continue;
      if (!within(el.getBoundingClientRect(), frame)) flag('chart outside frame ' + el.tagName);
    }
    for (const el of content.querySelectorAll('.reader-hero,.reader-duo')) {
      if (!el.getClientRects().length) continue;
      const title = el.closest('.reader-title');
      if (['h2','h3'].some(tag=>title.querySelector(tag).getBoundingClientRect().right > el.getBoundingClientRect().left+1))
        flag('headline overlaps logo');
    }
    if (!within(paper.getBoundingClientRect(), frame)) flag('paper outside frame');
    for (const el of slide.querySelectorAll('article,article *')) {
      if (el.closest('[aria-hidden=true],.landscape,svg:not(.skyline,.rhythm,.heatmap-svg,.sparkline)')) continue;
      if (!el.getClientRects().length) continue;
      if (el.matches('.tower-number,.heatmap-svg text,.skyline text,.rhythm text,.sparkline text')) {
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
    if (document.querySelector('#webgl-stage.live,#webgl-stage[data-renderer],#transition-stage[data-effect],main[data-turn],.digit-tray,video[src]')) issues.push('export has motion layers');
    if (!target.matches('.reader-page') && !document.fonts.check('32px "Wrapped Display"', '年5')) issues.push('font not ready');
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
  const p = await browser.newPage({viewport:{width:540,height:720}, hasTouch:true,locale:'zh-CN'});
  const problems = [];
  p.on('pageerror', e => problems.push(e.message));
  p.on('request', r => { if (/^https?:/.test(r.url())) problems.push('network request'); });
  await p.goto(report+'?skipIntro=1');
  const ids = await p.locator('.slide').evaluateAll(els => els.map(e => e.id));
  const months = Array.from({length:12},(_,i) => 'month-'+String(i+1).padStart(2,'0'));
  assert.deepEqual(ids.filter(id=>/^month-\d/.test(id)),months);
  const extras = await p.locator('template[id^="edition-"]').evaluateAll(t=>t.map(e=>e.id.slice(8)));
  const variants = [...ids,'opening&side=B','finale&theme=red','finale&theme=green',...months.map(id=>id+'&lang=en'),
    ...extras.flatMap(id=>[id+'&edition=full',id+'&edition=full&lang=en'])];
  const ready = () => p.evaluate(async () => { await document.fonts.ready; await new Promise(r=>requestAnimationFrame(r)); });
  for (const [width,height] of [[540,720],[540,960],[1080,1440],[1080,1920],[640,480]]) {
    await p.setViewportSize({width,height});
    let passed = 0;
    for (const id of variants) {
      await p.goto(report+'?card='+id);
      await ready();
      const faults = await p.evaluate(checkPage);
      if (id.includes('edition=full') && await p.locator('.export-target.reader-page .reader-body').count()!==1)
        faults.push('full reader-page missing');
      if (faults.length) problems.push({width,height,id,faults});
      else passed++;
    }
    console.log('Export',width,height,passed+'/'+variants.length);
  }
  await p.emulateMedia({reducedMotion:'reduce'});
  for (const width of [320,375,390,430,540,768,960,1440]) {
    await p.setViewportSize({width,height:850});
    await p.goto(report+'?skipIntro=1');
    await ready();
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
    await ready();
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
  assert.ok(await p.locator('#numbers .counter').evaluateAll(els=>els.length >= 4 && els.every(c=>c.textContent===c.dataset.final)));
  await p.keyboard.press('ArrowUp');
  await p.keyboard.press('ArrowLeft');
  assert.equal(await current(),'cover');
  await p.keyboard.press('Space');
  assert.equal(await current(),'opening');
  const cdp = await p.context().newCDPSession(p);
  for (const [type, x] of [['touchStart',325],['touchMove',260],['touchMove',92],['touchEnd',0]]) {
    await cdp.send('Input.dispatchTouchEvent',{type,touchPoints:x?[{x,y:80}]:[]});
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
  for (let i=ids.indexOf('month-12');i<ids.indexOf('finale');i++) await p.keyboard.press('ArrowRight');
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
  assert.deepEqual(properties.filter(k => !['offset','computedOffset','easing','composite','opacity','transform','strokeDashoffset'].includes(k)),[]);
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
    HTMLCanvasElement.prototype.getContext = () => null; // Isolate the timing test from GPU workload.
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
