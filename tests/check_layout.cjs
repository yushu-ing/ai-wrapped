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
  const clipRect = (a, b) => {
    const left = Math.max(a.left, b.left);
    const right = Math.min(a.right, b.right);
    const top = Math.max(a.top, b.top);
    const bottom = Math.min(a.bottom, b.bottom);
    return {left, right, top, bottom, width: Math.max(0, right - left), height: Math.max(0, bottom - top)};
  };
  const test = slide => {
    const paper = slide.querySelector('.paper');
    const frame = slide.getBoundingClientRect();
    const content = slide.querySelector('.content');
    const textRects = [];
    const flag = msg => issues.push(slide.id + ' ' + msg);
    if (frame.width < 1 || frame.height < 1) flag('invisible');
    if (content.scrollHeight > content.clientHeight+2) flag('vertical overflow');
    if (content.scrollWidth > content.clientWidth+2) flag('horizontal overflow');
    const chart = content.querySelector('.heatmap-svg');
    if (chart) {
      const tiles = [...chart.querySelectorAll('rect')];
      const months = [...chart.querySelectorAll('text')];
      const grid = chart.getBoundingClientRect();
      const cell = tiles[0].getBoundingClientRect();
      if (![365,366].includes(tiles.length) || months.length!==12 ||
          new Set(months.map(label=>label.getAttribute('y'))).size!==2 ||
          new Set(tiles.map(tile=>tile.getAttribute('y'))).size!==14) flag('incomplete calendar bands');
      if (grid.width < paper.getBoundingClientRect().width*.88 || cell.width < grid.width*.029 ||
          Math.abs(cell.width-cell.height)>.1) flag('small or distorted day tiles');
      if (innerWidth>=360 && innerWidth<=430 && innerHeight>=640 && cell.width<9.3)
        flag('day tiles too small on mobile');
      for (const tile of tiles) if (!within(tile.getBoundingClientRect(),grid)) flag('clipped tile');
    }
    const readerBar = slide.querySelector('.reader-bar');
    if (readerBar) {
      const visible = selector => [...slide.querySelectorAll(selector)].filter(el=>el.getClientRects().length);
      const dates = visible('.press-date'), marks = visible('mark.hl');
      const month = readerBar.querySelector('.issue-month');
      if (!month || !within(month.getBoundingClientRect(),frame) ||
          parseFloat(getComputedStyle(month).fontSize)<42) flag('missing or small month');
      if (slide.querySelector('.reader-body')) {
        if (dates.length !== 1) flag('missing issue date');
        if (marks.length<1 || marks.length>3) flag('missing or excessive highlights');
        if (parseFloat(getComputedStyle(slide.querySelector('article')).fontSize) < 12) flag('type too small');
        for (const date of dates) {
          if (!new RegExp('^2026\\.'+slide.id.slice(-2)+'(?:\\.\\d\\d(–\\d\\d)?)?$').test(date.textContent))
            flag('date from a different issue');
          if (!within(date.getBoundingClientRect(),frame) || parseFloat(getComputedStyle(date).fontSize)<26)
            flag('missing, small or clipped date');
        }
      }
      if (slide.querySelector('.reader-body') && /^month-0[1-6]$/.test(slide.id)) {
        const photos = visible('.news-hero');
        const key = slide.id.slice(-2);
        const ratio = {'01':2,'02':12/7,'03':16/7,'04':16/9,'05':12/7}[key];
        if (ratio ? photos.length!==1 || photos[0].dataset.photo!==key : photos.length!==0)
          flag('wrong article photo');
        if (!ratio) {
          const logos = visible('.press-brands .brand');
          if (logos.length<2 || logos.some(el=>el.getBoundingClientRect().width<paper.getBoundingClientRect().width*.14))
            flag('missing primary brand art');
        }
        if (key==='05' && !visible('figcaption')[0]?.textContent.includes('Steve Jurvetson · CC BY 2.0'))
          flag('missing photographer credit');
        for (const el of photos) {
          const photo = el.getBoundingClientRect(), style = getComputedStyle(el,'::before');
          if (!within(photo,content.getBoundingClientRect()) || photo.width < content.getBoundingClientRect().width*.88 ||
              Math.abs(photo.width/photo.height-ratio)>.01 || style.backgroundSize!=='contain' ||
              !style.backgroundImage.includes('data:image/jpeg;base64,')) flag('missing or clipped article photo');
          if (style.animationName !== 'none' || style.transform !== 'none') flag('moving article photo');
          for (const line of content.querySelectorAll('h2,h3,p,.reader-meta,figcaption')) {
            const box = line.getBoundingClientRect();
            if (Math.min(photo.right,box.right) - Math.max(photo.left,box.left) > 1 &&
                Math.min(photo.bottom,box.bottom) - Math.max(photo.top,box.top) > 1) flag('photo overlaps text');
          }
        }
      }
      for (const mark of marks) {
        const ink = getComputedStyle(mark), pen = getComputedStyle(mark,'::before');
        if (pen.backgroundColor!=='rgb(255, 232, 84)' || ink.color!=='rgb(13, 21, 48)' ||
            !new DOMMatrix(pen.transform).isIdentity || pen.animationName!=='none') flag('unfinished highlighter');
        if (!within(mark.getBoundingClientRect(),frame)) flag('clipped highlighter');
        if (mark.closest('[data-edition]').dataset.edition!==document.documentElement.dataset.language)
          flag('wrong translation');
      }
    }
    // Check collector card slots stay strictly within their card canvas.
    const collector = slide.querySelector('.collector-card.card-plate-mode');
    if (collector && slide.dataset.pack !== 'sealed' && slide.dataset.pack !== 'opening') {
      const face = collector.dataset.flipped === 'true'
        ? collector.querySelector('.cc-back .cc-canvas')
        : collector.querySelector('.cc-front .cc-canvas');
      if (face) {
        const canvasBox = face.getBoundingClientRect();
        if (canvasBox.width > 10 && canvasBox.height > 10) {
          for (const slot of face.querySelectorAll('.cc-slot')) {
            if (!slot.getClientRects().length) continue;
            if (!within(slot.getBoundingClientRect(), canvasBox)) {
              flag('card slot outside canvas ' + (slot.dataset.key || slot.className));
            }
          }
        }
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
    for (const el of content.querySelectorAll('.tower,.heatmap-svg,.rhythm,.calendar,.radar,.orbit,.sparkline,.share-line,.month-ring,.month-scene,.reader-hero,.reader-duo')) {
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
      if (!el.getClientRects().length && getComputedStyle(el).display!=='contents') continue;
      if (el.matches('.tower-number,.heatmap-svg text,.skyline text,.rhythm text,.sparkline text')) {
        if (!within(el.getBoundingClientRect(), el.ownerSVGElement.getBoundingClientRect())) flag('chart label outside SVG');
      }
      if (el instanceof SVGElement) continue;
      // A long chat title has a deliberate one-line ellipsis. Its bounding
      // box must remain entirely between the track number and the turn count.
      if (el.matches('.tracks b')) {
        const style = getComputedStyle(el);
        const row = el.closest('li');
        const rect = el.getBoundingClientRect();
        if (style.textOverflow!=='ellipsis' || style.overflow!=='hidden' || style.whiteSpace!=='nowrap' ||
            rect.height>parseFloat(style.lineHeight)*rect.width/el.offsetWidth+1 || !within(rect,frame) ||
            rect.left<row.firstElementChild.getBoundingClientRect().right ||
            rect.right>row.lastElementChild.getBoundingClientRect().left) flag('bad single-line track');
        continue;
      }
      // Album art is intentionally cropped to a circular portrait.
      // Still check every text fragment inside those frames below.
      if (el.clientWidth && el.scrollWidth > el.clientWidth+2 &&
          !el.matches('.emblem')) {
        flag('width ' + el.className);
      }
      const cardSlot = el.closest('.collector-card.card-plate-mode .cc-slot');
      const cardSlotBox = cardSlot ? cardSlot.getBoundingClientRect() : null;
      for (const child of el.childNodes) {
        if (child.nodeType !== Node.TEXT_NODE || !child.textContent.trim()) continue;
        const range = document.createRange();
        range.selectNodeContents(child);
        for (const rawRect of range.getClientRects()) {
          if (rawRect.width < 1 || rawRect.height < 1) continue;
          // Display fonts (Wrapped Tall/Poster) carry WOFF2 em-box ascent/descent beyond
          // their tight CSS line-height; clamp to the overflow:hidden .cc-slot box so we
          // measure actual painted ink regions without relaxing real overlap or bounds checks.
          const rect = cardSlotBox ? clipRect(rawRect, cardSlotBox) : rawRect;
          if (rect.width < 1 || rect.height < 1) continue;
          const crop = el.closest('.face,.emblem');
          if (!within(rect, frame) || (crop && !within(rect,crop.getBoundingClientRect()))) flag('text outside ' + el.className);
          for (const [other, box, otherSlot] of textRects) {
            if (other === el) continue;
            if (cardSlot && otherSlot === cardSlot) continue;
            const dx = Math.min(rect.right,box.right)-Math.max(rect.left,box.left);
            const dy = Math.min(rect.bottom,box.bottom)-Math.max(rect.top,box.top);
            if (dx > 2 && dy > .28 * Math.min(box.height,rect.height)) {
              flag('collision ' + el.tagName + '.' + el.className + ' / ' + other.tagName + '.' + other.className);
            }
          }
          textRects.push([el, rect, cardSlot]);
        }
      }
    }
  };
  if (!target && document.querySelector('.toolbar').scrollWidth>innerWidth+1) issues.push('toolbar overflow');
  if (target) {
    if (document.getAnimations().length) issues.push('export has live animations');
    if (document.querySelector('#webgl-stage.live,#webgl-stage[data-renderer],main[data-turn],.digit-tray,video[src]')) issues.push('export has motion layers');
    if (!target.matches('.reader-page') && !document.fonts.check('32px "Wrapped Display"', '年5')) issues.push('font not ready');
    if (document.querySelector('dialog[open]') || document.querySelector('nav').offsetHeight) issues.push('overlay');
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
    // Desktop 2-column Panorama must never leave a half-screen orphan gap before #share-card.
    if (innerWidth >= 960) {
      const sc = document.getElementById('share-card');
      const prev = sc?.previousElementSibling;
      const mainBox = document.querySelector('main')?.getBoundingClientRect();
      if (sc && prev && mainBox) {
        const prevBox = prev.getBoundingClientRect();
        if (Math.abs(mainBox.right - prevBox.right) > 20) {
          issues.push('panorama orphan gap before share-card after ' + prev.id);
        }
      }
    }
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
  assert.equal(ids[0], 'opening');
  assert.equal(ids.at(-1), 'share-card');
  const extras = await p.locator('template[id^="edition-"]').evaluateAll(t=>t.map(e=>e.id.slice(8)));
  const variants = [...ids,'opening&side=B','share-card&side=B',...ids.map(id=>id+'&lang=en'),
    'opening&side=B&lang=en','share-card&side=B&lang=en',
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
  for (const lang of ['zh','en']) for (const [width,height] of [
    [320,850],[360,640],[375,850],[390,844],[430,932],[540,850],[768,850],[960,850],[1440,850]
  ]) {
    await p.setViewportSize({width,height});
    await p.goto(report+'?skipIntro=1&lang='+lang);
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
    if (faults.length) problems.push({lang,width,height,faults});
  }
  console.log('Scroll widths checked. Issues:',JSON.stringify(problems).slice(0,4500));
  for (const lang of ['zh','en']) for (const [width,height] of [[320,568],[360,640],[390,844],[430,932],[844,390],[1440,900]]) {
    await p.setViewportSize({width,height});
    await p.goto(report+'?skipIntro=1&lang='+lang);
    await ready();
    await p.click('#story');
    for (const id of ids) {
      if (id !== ids[0]) await p.keyboard.press('ArrowRight');
      assert.equal(await p.locator('.current').getAttribute('id'),id);
      const faults = await p.evaluate(checkPage);
      if (faults.length) problems.push({lang,width,height,id,faults});
    }
  }
  console.log('Story layouts checked. Issues:',JSON.stringify(problems).slice(0,4500));
  assert.deepEqual(problems,[]);

  // Verify #swat-modal fits cleanly on 360x640 and 390x844 mobile viewports in both ZH and EN.
  for (const lang of ['zh', 'en']) {
    for (const [width, height] of [[360, 640], [390, 844]]) {
      await p.setViewportSize({width, height});
      await p.goto(report+'?skipIntro=1&lang='+lang);
      await ready();
      if (await p.locator('[data-open-swat]').count()) {
        await p.locator('[data-open-swat]').click();
        await p.waitForSelector('#swat-modal[open]');
        const modalCheck = await p.evaluate(() => {
          const sheet = document.querySelector('#swat-modal .swat-sheet').getBoundingClientRect();
          const close = document.querySelector('#swat-modal .swat-close').getBoundingClientRect();
          const h2 = document.querySelector('#swat-modal .swat-head h2').getBoundingClientRect();
          return {
            vw: innerWidth,
            sheetLeft: sheet.left, sheetRight: sheet.right,
            closeLeft: close.left, closeRight: close.right,
            h2Right: h2.right,
          };
        });
        assert.ok(modalCheck.closeRight <= modalCheck.vw + 1, `swat close clipped on ${width} ${lang}: ${JSON.stringify(modalCheck)}`);
        assert.ok(modalCheck.closeLeft >= modalCheck.h2Right - 1, `swat h2 overlaps close on ${width} ${lang}: ${JSON.stringify(modalCheck)}`);
        assert.ok(modalCheck.sheetRight <= modalCheck.vw + 1 && modalCheck.sheetLeft >= -1, `swat sheet clipped: ${JSON.stringify(modalCheck)}`);
        await p.keyboard.press('Escape');
        assert.equal(await p.locator('#swat-modal[open]').count(), 0);
      }
    }
  }

  await p.setViewportSize({width:390,height:844});
  await p.goto(report);
  await p.waitForSelector('#intro-theater.ready');
  await p.click('#start');
  const current = () => p.locator('.current').getAttribute('id');
  assert.equal(await current(),'opening');
  await p.click('.flip-card');
  assert.equal(await p.locator('.flip-card').getAttribute('aria-pressed'),'true');
  await p.click('.flip-toggle');
  assert.equal(await p.locator('.flip-card').getAttribute('aria-pressed'),'false');
  await p.keyboard.press('ArrowDown');
  assert.equal(await current(),'numbers');
  assert.ok(await p.locator('#numbers .counter').evaluateAll(els=>els.length >= 4 && els.every(c=>c.textContent===c.dataset.final)));
  await p.keyboard.press('ArrowUp');
  assert.equal(await current(),'opening');
  const cdp = await p.context().newCDPSession(p);
  for (const [type, x] of [['touchStart',325],['touchMove',260],['touchMove',92],['touchEnd',0]]) {
    await cdp.send('Input.dispatchTouchEvent',{type,touchPoints:x?[{x,y:80}]:[]});
  }
  assert.equal(await current(),'numbers');
  await p.keyboard.press('ArrowDown');
  assert.equal(await current(),'apps');
  await p.click('#scroll');
  await p.click('.jumps [data-to="month-12"]');
  await p.click('#story');
  assert.equal(await current(),'month-12');
  await p.click('#replay');
  await p.click('#start');
  await p.emulateMedia({reducedMotion:'no-preference'});
  await p.click('#replay');
  await p.click('#skip');
  assert.equal(await p.locator('#intro-theater').isVisible(),false);
  await p.setViewportSize({width:1440,height:900});
  await p.goto(report+'?skipIntro=1');
  await p.click('.jumps [data-to="month-10"]');
  await p.waitForFunction(() => Math.abs(document.getElementById('month-10').getBoundingClientRect().top -
    document.querySelector('nav').getBoundingClientRect().bottom) < 2);
  await p.waitForFunction(() => document.querySelector('.jumps [aria-current]')?.dataset.to === 'month-10');
  await p.click('#story');
  assert.equal(await current(),'month-10');
  // Space key works immediately after clicking #story (focus blurred cleanly).
  await p.keyboard.press('Space');
  assert.equal(await current(),'month-11');
  await p.setViewportSize({width:390,height:844});
  await p.goto(report);
  await p.waitForSelector('#intro-theater.ready');
  assert.equal(await p.locator('#percent').textContent(),'100%');
  await p.click('#start');
  await p.keyboard.press('ArrowRight');
  await p.waitForSelector('.counter .digit-tray');
  const properties = await p.evaluate(() => [...new Set(document.getAnimations().flatMap(a =>
    a.effect.getKeyframes().flatMap(k => Object.keys(k))))]);
  assert.deepEqual(properties.filter(k => !['offset','computedOffset','easing','composite','opacity','transform','strokeDashoffset'].includes(k)),[]);
  await p.waitForFunction(()=>!document.querySelector('.counter .digit-tray'));
  assert.ok(await p.locator('.counter').evaluateAll(els => els.every(c => c.textContent === c.dataset.final)));
  await p.waitForFunction(()=>!document.querySelector('.leaving'));
  assert.equal(await p.locator('.slide:visible').count(),1);
  assert.deepEqual(problems,[]);
  console.log('Intro, replay, motion, keyboard, swipe, flip, month jumps, swat modal and offline check passed.');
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
