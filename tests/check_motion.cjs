// Live acceptance test for a populated 2026 report. Uses only the local HTML and Chrome.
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
  page.setDefaultTimeout(6500);
  return page;
};
const current = page => page.locator('.current').getAttribute('id');
const next = async (page,id) => {
  await page.keyboard.press('ArrowRight');
  assert.equal(await current(page),id);
};
const ready = page => page.waitForFunction(() => !document.querySelector('.leaving,.peeking,.closing,main[data-turn],#transition-stage[data-effect]'));

async function inspectGPU(page, expected) {
  await page.waitForSelector('#webgl-stage.live');
  // Sample a live frame immediately after the two WebGL draws, before compositing.
  const result = await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => {
    const c = document.querySelector('#webgl-stage');
    const gl = c.getContext(c.dataset.renderer);
    const program = gl.getParameter(gl.CURRENT_PROGRAM);
    const pixels = new Uint8Array(96*96*4);
    gl.readPixels(28,Math.floor(c.height*.41),96,96,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
    const state = {};
    for (const name of ['Near','Far','Warp','Travel','Look','Fire','Hush']) {
      const loc = gl.getUniformLocation(program,'u'+name);
      if (loc !== null) state[name] = gl.getUniform(program,loc);
    }
    resolve({renderer:c.dataset.renderer, error:gl.getError(), linked:gl.getProgramParameter(program,gl.LINK_STATUS),
      bright:pixels.some(px => px>1), mood:c.dataset.mood, axis:c.dataset.axis, state});
  })));
  assert.equal(result.renderer,expected);
  assert.equal(result.error,0);
  assert.equal(result.linked,true);
  assert.ok(result.bright,'GL surface has no visible pixels');
  return result;
}

// Inspect the composited screenshot, including every scrim, chart and heading.
// Two opposite filters applied to the movie alone must change a substantial
// part of its on-screen rectangle. currentTime alone cannot detect occlusion.
async function visibleFootage(page, selector) {
  const v = page.locator(selector);
  await page.waitForFunction(sel=>+getComputedStyle(document.querySelector(sel)).opacity>.98, selector);
  const clip = await v.evaluate(el=>{
    const a = el.getBoundingClientRect(), b = el.parentElement.getBoundingClientRect();
    const x = Math.ceil(Math.max(0,a.left,b.left)), y = Math.ceil(Math.max(0,a.top,b.top));
    return {x,y,width:Math.floor(Math.min(innerWidth,a.right,b.right)-x),
      height:Math.floor(Math.min(innerHeight,a.bottom,b.bottom)-y)};
  });
  assert.ok(clip.width>80 && clip.height>80, selector+' movie too small');
  const frames = [];
  try {
    for (const filter of ['brightness(0)','brightness(0) invert(1)']) {
      await v.evaluate((el,value)=>el.style.filter=value,filter);
      frames.push((await page.screenshot({clip})).toString('base64'));
    }
  } finally {
    await v.evaluate(el=>el.style.removeProperty('filter'));
  }
  const ratio = await page.evaluate(async frames=>{
    const samples = await Promise.all(frames.map(async data=>{
      const bytes = Uint8Array.from(atob(data),ch=>ch.charCodeAt(0));
      const image = await createImageBitmap(new Blob([bytes],{type:'image/png'}));
      const ctx = new OffscreenCanvas(image.width,image.height).getContext('2d');
      ctx.drawImage(image,0,0);
      return ctx.getImageData(0,0,image.width,image.height).data;
    }));
    const [a,b] = samples;
    let changed = 0;
    for (let i=0;i<a.length;i+=4) if (b[i]+b[i+1]+b[i+2]-a[i]-a[i+1]-a[i+2]>192) changed++;
    return changed*4/a.length;
  },frames);
  const minimum = selector.startsWith('#clock') ? .2 : .43;
  assert.ok(ratio>minimum,selector+' obscured, visible fraction '+ratio);
}

async function playing(page, container, name, expected=[name]) {
  const selector = container+' video[data-loop="'+name+'"]';
  await page.waitForFunction(sel => {
    const video = document.querySelector(sel);
    return video && !video.paused && video.readyState >= 2 && video.currentTime > .02 &&
      video.currentSrc.startsWith('blob:') && video.classList.contains('is-playing');
  },selector);
  const v = page.locator(selector);
  const info = await v.evaluate(el=>[el.dataset.loop,el.currentSrc,el.currentTime,el.videoWidth,el.videoHeight]);
  assert.equal(info[0],name);
  await page.waitForFunction(([sel,time])=>document.querySelector(sel).currentTime !== time,[selector,info[2]]);
  assert.deepEqual(await page.evaluate(()=>[...document.querySelectorAll('video')].filter(v=>!v.paused)
    .map(v=>v.dataset.loop)), expected);
  if (!container.startsWith('dialog')) await ready(page);
  await visibleFootage(page, selector);
  if (name==='starship_catch') assert.deepEqual(info.slice(3),[540,720]);
  tested.add(name);
  surfaces.add(container);
  return info[1];
}

async function wheelsAndDrags(page, discSource) {
  const mouse = page.mouse;
  // A decaying tail on the same axis, including a long frame, stays latched.
  await mouse.wheel(4,96);
  await page.waitForSelector('#opening.current');
  const surge = await inspectGPU(page,'webgl2');
  assert.equal(surge.axis,'x'); // A downward wheel swings this deck horizontally.
  assert.ok(surge.state.Warp > .01);
  for (const amount of [82,61,45,23,9,4,1]) await mouse.wheel(0,amount);
  await ready(page);
  assert.equal(await current(page),'opening');
  assert.ok(!await page.locator('.pager').evaluate(el=>el.classList.contains('hint')));
  const card = page.locator('.flip-card');
  await card.hover();
  await mouse.move(300,291);
  await page.waitForFunction(()=>parseFloat(document.querySelector('.flip-scene').style.getPropertyValue('--ry')) > .25);
  assert.ok((await inspectGPU(page,'webgl2')).state.Look[0] > 0);
  await mouse.down();
  await mouse.move(123,290,{steps:5});
  await mouse.up();
  assert.equal(await current(page),'opening'); // The flip button owns this gesture.
  if (await card.getAttribute('aria-pressed')==='true') await page.click('.flip-toggle');
  await card.click();
  assert.equal(await card.getAttribute('aria-pressed'),'true');
  await page.click('.flip-toggle');
  await mouse.wheel(99,0);
  await page.waitForSelector('#numbers.current');
  assert.equal((await inspectGPU(page,'webgl2')).axis,'x');
  await ready(page);
  await mouse.wheel(-109,2);
  await page.waitForSelector('#opening.current');
  await ready(page);
  await mouse.wheel(0,100);
  await page.waitForSelector('#numbers.current');
  await ready(page);
  // A slow, short pull springs back. Dragging across the threshold follows the
  // pointer in real time and shows the adjacent slide before the release.
  await mouse.move(290,403);
  await mouse.down();
  await mouse.move(265,400,{steps:4});
  await page.waitForSelector('.peeking');
  await page.waitForTimeout(130);
  await mouse.up();
  assert.equal(await current(page),'numbers');
  assert.equal(await page.locator('.peeking').count(),0);
  await mouse.move(324,405);
  await mouse.down();
  await mouse.move(165,408,{steps:5});
  await page.waitForSelector('#word-duel.peeking');
  const pose = await page.locator('.current').evaluate(el=>el.style.transform);
  assert.match(pose,/translate3d\(-/);
  assert.match(pose,/rotateY\(-/);
  await mouse.up();
  assert.equal(await current(page),'word-duel');
  await ready(page);
  await mouse.wheel(0,100);
  await page.waitForSelector('#apps.current');
  assert.equal(await playing(page,'#apps','crystal_vinyl'),discSource);
  await ready(page);
  await mouse.move(90,330);
  await page.waitForFunction(()=>parseFloat(document.querySelector('.emblem').style.getPropertyValue('--ry')) < -.5);
  const cdp = await page.context().newCDPSession(page);
  const touch = (type,x,y) => cdp.send('Input.dispatchTouchEvent',{type,touchPoints:x ? [{x,y}] : []});
  await touch('touchStart',230,555);
  await touch('touchMove',230,492);
  await touch('touchMove',230,299);
  await page.waitForSelector('#month-echo.peeking');
  assert.match(await page.locator('.current').evaluate(el=>el.style.transform),/rotateX\([1-9]/);
  await touch('touchEnd');
  assert.equal(await current(page),'month-echo');
  await ready(page);
  await touch('touchStart',28,76);
  await touch('touchMove',115,75);
  await touch('touchMove',245,75);
  await touch('touchEnd');
  assert.equal(await current(page),'apps');
  await ready(page);
  await touch('touchStart',250,370);
  await touch('touchMove',95,380);
  await touch('touchCancel');
  assert.equal(await current(page),'apps');
  assert.equal(await page.locator('.peeking').count(),0);
  await cdp.detach();
}

async function reelLabels(page) {
  return page.locator('.current').evaluate(s => {
    const stats = Array.from(s.querySelectorAll('.counter')).filter(el=>el.getClientRects().length);
    return stats.map(el=>{
      const tray = el.querySelector('.digit-tray');
      const digits = [...(tray?.children || [])].map(cell=>cell.firstChild?.textContent).join('');
      return {label:el.dataset.final, answer:el.firstElementChild.textContent, digits,
        rolling:tray?.querySelectorAll('.reel').length, animations:tray?.getAnimations({subtree:true}).length};
    });
  });
}

// Seek Chrome's actual pseudo-element animation to avoid sampling races on
// machines that finish an entire gesture between two Playwright operations.
async function verifyHighlighter(page) {
  const samples = await page.locator('.current').evaluate(s=>{
    const marks = [...s.querySelectorAll('mark.hl')].filter(m=>m.getClientRects().length);
    return marks.map(mark=>{
      const pen = mark.getAnimations({subtree:true}).find(a=>a.animationName==='highlight');
      if (!pen) return null;
      const {delay,duration} = pen.effect.getTiming();
      const scales = [];
      const oldTime = pen.currentTime;
      for (const t of [0, .5, 1]) {
        pen.currentTime = delay+t*duration;
        const style = getComputedStyle(mark,'::before');
        scales.push(new DOMMatrix(style.transform).a);
      }
      pen.currentTime = oldTime;
      return {delay,duration,scales,origin:getComputedStyle(mark,'::before').transformOrigin};
    });
  });
  assert.ok(samples.length>0 && samples.length<=3);
  for (const sample of samples) {
    assert.ok(sample && sample.delay>=380 && sample.delay<=800);
    assert.match(sample.origin,/^0px /);
    const [start,mid,end] = sample.scales;
    assert.ok(start===0 && mid>0 && mid<1 && end===1,JSON.stringify(sample));
  }
}

async function verifyMotion(browser) {
  const page = bind(await browser.newPage({locale:'zh-CN',hasTouch:true,viewport:{width:390,height:844}}));
  await page.goto(url);
  const discSource = await playing(page,'dialog .record','crystal_vinyl',['hero_horizon','crystal_vinyl']);
  await page.waitForSelector('dialog.ready');
  await page.waitForFunction(()=>+getComputedStyle(document.querySelector('.recording')).opacity===0);
  const source = await playing(page,'dialog .sky','hero_horizon');
  const first = await page.locator('.active-month').first().getAttribute('data-to');
  assert.equal(await page.locator('dialog .jump-active, #cover .jump-active').count(),0);
  await page.click('#start');
  assert.equal(await playing(page,'#cover','hero_horizon'),source);
  assert.equal((await inspectGPU(page,'webgl2')).mood,'cover');
  assert.equal(await page.locator('.pager.hint').count(),1);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('DOM.enable');
  await cdp.send('CSS.enable');
  const {root} = await cdp.send('DOM.getDocument');
  const {nodeId} = await cdp.send('DOM.querySelector',{nodeId:root.nodeId,selector:'#cover .lockup'});
  const {fonts} = await cdp.send('CSS.getPlatformFontsForNode',{nodeId});
  assert.ok(fonts.some(f=>f.isCustomFont && f.familyName==='Wrapped Display' && f.glyphCount>0));
  await cdp.detach();
  await wheelsAndDrags(page,discSource);
  console.log('WebGL2 draws pixels. Wheel axes, inertial tail, pointer tilt, click, drag, snap and touch passed.');
  await next(page,'month-echo');
  await next(page,'seasons');
  await ready(page);
  await page.mouse.move(295,310);
  await page.waitForFunction(()=>parseFloat(document.querySelector('.seasons .seasons').style.getPropertyValue('--ry')) > .25);
  await next(page,'clock');
  await playing(page,'#clock','night_moon_sky');
  await next(page,'heatmap');
  await next(page,'words');
  await next(page,'month-01');
  await next(page,'month-02');
  await ready(page);
  await page.waitForFunction(()=>!document.querySelector('#webgl-stage.live'));
  await page.mouse.move(80,420);
  await page.waitForFunction(()=>parseFloat(document.querySelector('.reader-page.current .paper').style.getPropertyValue('--ry')) < -.08);
  const paper = page.locator('.current .paper');
  assert.match(await paper.innerText(),/养龙虾.*武BOT/);
  assert.equal(await page.locator('.current').getAttribute('data-layout'),'feature-hero');
  assert.equal(await page.locator('.current .reader-hero:visible [data-brand=openclaw]').count(),1);
  const photo = page.locator('.current .news-hero:visible');
  assert.equal(await photo.getAttribute('data-photo'),'02');
  assert.equal(await photo.evaluate(el=>getComputedStyle(el,'::before').animationName),'pan');
  assert.match(await paper.innerText(),/2026\.02\.05–19/);
  await page.click('#language');
  await verifyHighlighter(page);
  assert.match(await paper.innerText(),/The Lobster Rush/);
  assert.equal(await photo.getAttribute('data-photo'),'02');
  assert.doesNotMatch(await paper.innerText(),/[\u4e00-\u9fff]{2}/);
  assert.equal(await page.locator('html').getAttribute('lang'),'en');
  assert.equal(await page.locator('.toolbar').innerText().then(t=>t.includes('Panorama')),true);
  await page.click('.current .jump-issue');
  assert.equal(await current(page),first);
  await ready(page);
  assert.equal(await page.locator('.current .event').count(),0);
  await page.click('#language');
  assert.equal(await page.locator('html').getAttribute('lang'),'zh-CN');
  const news = first.replace('month-','news-');
  const readerLayout = await page.locator('#edition-'+news).getAttribute('data-layout');
  const kpiValues = await paper.locator('.kpis .counter').evaluateAll(nodes=>nodes.map(n=>n.dataset.final));
  await next(page,news);
  await verifyHighlighter(page);
  await ready(page);
  const date = await paper.locator('.press-date:visible').innerText();
  await paper.locator('.issue-toggle').click();
  assert.equal(await current(page),news);
  assert.equal((await paper.locator('.press-date').innerText()).slice(0,7),date.slice(0,7));
  assert.equal(await page.locator('.current.reader-page .reader-copy:visible').count(),1);
  assert.equal(await page.locator('.current').getAttribute('data-layout'),readerLayout);
  assert.equal(await page.locator('#webgl-stage.live').count(),0);
  await verifyHighlighter(page);
  await page.click('#language');
  assert.match(await paper.innerText(),/July/);
  await page.keyboard.press('Escape');
  assert.equal(await current(page),news);
  assert.ok((await page.locator('.location').innerText()).endsWith('1/2'));
  await page.click('#language');
  assert.ok(!await page.evaluate(()=>document.getAnimations().some(a=>a.id==='read-edition')));
  await page.click('#language');
  assert.equal(await page.locator('.current.reader-page').count(),0);
  assert.equal(await page.locator('.current').getAttribute('data-layout'),null);
  assert.equal(await page.locator('.current').getAttribute('data-beat'),'1');
  assert.match(await paper.innerText(),/July/);
  await paper.locator('.issue-toggle').click();
  await paper.locator('footer .issue-toggle').click();
  assert.equal(await page.locator('.current .event:visible').count(),1);
  await page.keyboard.press('ArrowLeft');
  assert.deepEqual(await paper.locator('.kpis .counter').evaluateAll(nodes=>nodes.map(n=>n.dataset.final)),kpiValues);
  await page.waitForSelector('#webgl-stage.live');

  await page.click('#replay');
  await page.click('dialog.ready #start');
  await page.click('#scroll');
  await page.click('.jumps [data-to="'+first+'"]');
  await page.waitForFunction(id=>document.querySelector('.jumps [aria-current]')?.dataset.to===id,first);
  await page.click('#story');
  assert.equal(await current(page),first);
  console.log('Synchronized editions, active-month shortcuts, all parallax surfaces and replay passed.');

  // Start a clean traversal to assert every visible statistic, including decimals
  // and separators, owns a compositor reel for each of its digits.
  await page.goto(url+'?skipIntro=1');
  await page.click('#story');
  const ids = await page.locator('.slide').evaluateAll(nodes=>nodes.map(el=>el.id));
  const rolled = new Map();
  const labels = new Set();
  for (const id of ids) {
    if (id!==ids[0]) await next(page,id);
    if (id==='share-card') {
      assert.equal(await page.locator('#share-card').getAttribute('data-pack'),'sealed');
      assert.equal(await page.locator('#share-card .digit-tray').count(),0);
      await page.click('#share-card .pack-tear-trigger');
      await page.waitForFunction(()=>{
        const v = document.querySelector('#share-card video.pack-video');
        return !!v && !!v.src && !v.paused;
      });
      tested.add('card_pack_open');
      surfaces.add('#share-card:card_pack_open');
      await page.waitForFunction(()=>document.querySelector('#share-card')?.dataset.pack==='opened',{timeout:6000});
    }
    const stats = await reelLabels(page);
    if (stats.length) rolled.set(id,stats.length);
    for (const {label,answer,digits,rolling,animations} of stats) {
      assert.equal(answer,label,id);
      assert.equal(digits,label,id+' tray '+label);
      assert.equal(rolling,label.match(/\d/g).length,id+' reels');
      assert.equal(animations,rolling,id+' compositor animations');
      labels.add(label);
    }
    if (id==='share-card') await page.waitForFunction(()=>!document.querySelector('#share-card.unsealing'));
    if (/^news-/.test(id)) await next(page,id);
    if (id==='crowns') await playing(page,'#crowns','crown_monolith');
    if (id==='starship') {
      await playing(page,'#starship','starship_catch');
      await ready(page);
      assert.ok((await inspectGPU(page,'webgl2')).state.Fire>.6);
    }
    if (id==='finale') {
      await playing(page,'#finale','prism_aurora');
      await ready(page);
      for (const color of ['green','red','blue']) {
        await page.click('[data-theme='+color+']');
        const before = await inspectGPU(page,'webgl2');
        assert.equal(before.mood,color);
        await page.waitForTimeout(260);
        const after = await inspectGPU(page,'webgl2');
        const component = ['red','green','blue'].indexOf(color);
        assert.ok(after.state.Near[component] > before.state.Near[component],color+' palette did not morph');
      }
    }
  }
  for (const id of ['cover','numbers','word-duel','apps','clock','heatmap','words','starship','mixtape','persona','models','crowns','finale']) {
    assert.ok(rolled.get(id)>0,id+' did not roll');
  }
  for (const id of await page.locator('.active-month').evaluateAll(els=>els.map(b=>b.dataset.to))) {
    assert.ok(rolled.get(id)>=4,id+' metrics did not roll');
  }
  assert.ok([...labels].some(s=>/\d,\d{3}/.test(s)));
  assert.ok([...labels].some(s=>/\d\.\d万/.test(s)));
  assert.equal(await current(page),'ada-stinger');
  assert.equal(await page.locator('#next').isDisabled(),true);
  await page.click('#ada-stinger [data-open-studio]');
  assert.equal(await page.locator('#studio-modal[open]').count(),1);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#studio-modal[open]').count(),0);
  // Step back to penultimate page: bonus mini-game (ChatGPT-mesh flyswatter vs flying Claude icons)
  await page.keyboard.press('ArrowLeft');
  assert.equal(await current(page),'swat-game');
  await page.click('#swat-game [data-swat-start]');
  assert.equal(await page.locator('#swat-game').getAttribute('data-playing'),'true');
  await page.waitForFunction(()=>document.querySelectorAll('#swat-game .swat-target').length>=3);
  const arenaBox = await page.locator('#swat-game [data-swat-arena]').boundingBox();
  await page.mouse.move(arenaBox.x + arenaBox.width/2, arenaBox.y + arenaBox.height/2);
  await page.mouse.down();
  await page.mouse.up();
  assert.ok(await page.locator('video').evaluateAll(nodes=>nodes.every(v=>v.paused)));
  assert.equal(tested.size,7);
  assert.equal(surfaces.size,9);
  assert.equal(await page.locator('video').count(),9);
  assert.equal(await page.locator('dialog video[src]').count(),0); // This pass skipped the intro.
  await ready(page);
  await page.keyboard.press('ArrowLeft');
  assert.equal(await current(page),'share-card');
  assert.equal(await page.locator('#share-card').getAttribute('data-pack'),'opened');
  assert.ok(await page.locator('#share-card .collector-card.card-plate-mode[data-card-id]').count()===1);
  await page.waitForFunction(()=>!document.querySelector('.digit-tray'));
  assert.ok(await page.locator('.counter').evaluateAll(nodes=>nodes.every(c=>c.textContent===c.dataset.final)));
  const [dl] = await Promise.all([
    page.waitForEvent('download'),
    page.click('#share-card [data-card-download]')
  ]);
  assert.match(dl.suggestedFilename(), /^ai-wrapped-.*\.png$/);
  // Flip collector card to 3D Blender card back, verify back download, and flip back
  await page.click('#share-card [data-card-flip]');
  assert.equal(await page.locator('#share-card .collector-card').getAttribute('data-flipped'),'true');
  assert.equal(await page.locator('#share-card .cc-back').getAttribute('aria-hidden'),'false');
  const [dlBack] = await Promise.all([
    page.waitForEvent('download'),
    page.click('#share-card [data-card-download]')
  ]);
  assert.match(dlBack.suggestedFilename(), /^ai-wrapped-.*-back\.png$/);
  await page.click('#share-card .repack-btn');
  assert.equal(await page.locator('#share-card').getAttribute('data-pack'),'sealed');
  assert.equal(await page.locator('#share-card .collector-card').getAttribute('data-flipped'),'false');
  await page.click('#share-card .pack-tear-trigger');
  await page.waitForFunction(()=>document.querySelector('#share-card')?.dataset.pack==='opened',{timeout:6000});
  await page.waitForFunction(()=>!document.querySelector('#share-card.unsealing'));
  console.log('Rolled', [...rolled.values()].reduce((a,b)=>a+b,0),'statistics across',rolled.size,'slides. All eight movies, 16-card blind-box pack tear, swat mini-game, themes and re-entry passed.');

  await page.keyboard.press('ArrowLeft');
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.waitForFunction(()=>!document.querySelector('.digit-tray,.leaving,#webgl-stage.live'));
  await page.keyboard.press('ArrowRight');
  assert.equal(await page.evaluate(()=>document.getAnimations().length),0);
  assert.ok(await page.locator('video').evaluateAll(els=>els.every(v=>v.paused)));
  await page.goto(url+'?lang=en');
  await page.click('#start');
  await page.click('#scroll');
  assert.equal(await page.locator('#webgl-stage').getAttribute('data-renderer'),null);
  assert.equal(await page.locator('video[src],.digit-tray').count(),0);
  await page.click('.jumps [data-to="'+first+'"]');
  await page.click('#story');
  assert.equal(await current(page),first);
  assert.equal(await page.locator('html').getAttribute('data-language'),'en');
  await next(page,news);
  await page.click('.current .issue-toggle');
  assert.equal(await page.evaluate(()=>document.getAnimations().length),0);
  assert.ok(await page.locator('.current mark.hl:visible').first().evaluate(el=>
    new DOMMatrix(getComputedStyle(el,'::before').transform).isIdentity));
  await page.close();
  console.log('Dated clippings, marker sweep and in-place full editions passed in both languages.');
}

// Real wheel input sets the direction. The chapter chooses its camera path.
// Advance a movie to one exact instant to compare the swimmer to the page edge.
async function inspectSwimmer(page, direction) {
  await page.waitForSelector('#whale-stage.swimming');
  const frame = await page.evaluate(sign => {
    const $ = sel => document.querySelector(sel);
    const stage = $('#whale-stage'), girl = $('.whale-swimmer'), leaving = $('.leaving');
    const motions = document.getAnimations().filter(a=>a.id==='whale-crossing' || a.id.startsWith('whale-push-left-'));
    for (const motion of motions) {
      motion.pause();
      motion.currentTime = .295*motion.effect.getTiming().duration;
    }
    const box = girl.getBoundingClientRect(), paper = leaving.getBoundingClientRect();
    return {count:motions.length, sprite:getComputedStyle(girl,'::before').backgroundImage.startsWith('url("data:image/webp;base64,'),
      bubbles:girl.querySelectorAll('i').length, axis:$('#webgl-stage').dataset.axis,
      turn:$('main').dataset.turn, width:box.width, moving:getComputedStyle(girl,'::before').animationName,
      ratio:box.width/box.height, fit:getComputedStyle(girl,'::before').backgroundSize,
      top:box.top-stage.getBoundingClientRect().top, bottom:stage.getBoundingClientRect().bottom-box.bottom,
      vx:box.left+box.width*(sign>0?.1:.9), edge:sign>0?paper.right:paper.left,
      within:box.right>0 && box.left<innerWidth && stage.clientWidth===innerWidth};
  },direction);
  assert.equal(frame.count,3);
  assert.equal(frame.turn,'whale-push-left');
  assert.equal(frame.axis,'x');
  assert.equal(frame.moving,'swim');
  assert.equal(frame.fit,'contain');
  assert.ok(Math.abs(frame.ratio-1.1)<.001 && frame.top>=0 && frame.bottom>=0,JSON.stringify(frame));
  assert.ok(frame.within && frame.sprite && frame.width>180 && frame.bubbles>=6,JSON.stringify(frame));
  assert.ok(Math.abs(frame.vx-frame.edge)<3,JSON.stringify(frame));
  await page.evaluate(()=>document.getAnimations().filter(a=>a.playState==='paused').forEach(a=>a.play()));
}

async function verifyBeats(browser) {
  const page = bind(await browser.newPage({locale:'en-US',hasTouch:true,viewport:{width:390,height:844}}));
  await page.goto(url);
  await page.click('dialog.ready #start');
  await page.click('#scroll');
  await page.click('.jumps [data-to="month-07"]');
  await page.click('#story');
  await ready(page);
  const wheel = async (dy,id,beat) => {
    await page.mouse.wheel(0,dy);
    await page.waitForFunction(([id,beat])=>{
      const s=document.querySelector('.current');
      return s.id===id && (!beat || s.dataset.beat===beat);
    },[id,beat]);
  };
  const phone = await page.context().newCDPSession(page);
  const touch = (type,x,y) => phone.send('Input.dispatchTouchEvent',{type,touchPoints:x ? [{x,y}] : []});
  const checkBeat = async (id,number) => {
    const currentSlide = page.locator('.current');
    assert.equal(await currentSlide.getAttribute('id'),id);
    assert.equal(await currentSlide.getAttribute('data-beat'),String(number));
    assert.equal(await currentSlide.locator('.event:visible').count(),number);
    assert.equal(await currentSlide.locator('.press-date:visible').count(),number);
    assert.equal(await currentSlide.locator('.event-seal:visible svg[data-brand]').count(),number);
    assert.equal(await currentSlide.locator('mark:visible').count(),number);
    assert.ok((await page.locator('.location').innerText()).endsWith(number+'/2'));
    const shots = await currentSlide.evaluate((s,n)=>{
      const item = s.querySelector('[data-event="'+n+'"]');
      const motions = item.getAnimations({subtree:true});
      const marks = motions.map(a=>a.id);
      const logo = motions.find(a=>a.id==='logo-punch');
      const poses = logo?.effect.getKeyframes().map(f=>f.transform);
      return {marks, poses, names: motions.map(a=>a.animationName)};
    },number);
    for (const anim of ['logo-punch','sheet-unfold','headline-in']) assert.ok(shots.marks.includes(anim),id+' '+anim);
    if (number===2) assert.ok(shots.marks.includes('insert-story'));
    assert.match(shots.poses[1],/scale\(2\./);
    await page.waitForFunction(()=>!document.getAnimations().some(a=>a.id==='logo-punch'||a.id==='headline-in'));
    await ready(page);
    assert.equal(await page.locator('#webgl-stage.live').count(),0);
  };
  for (let m=7;m<=12;m++) {
    const key = String(m).padStart(2,'0'), id = 'news-'+key;
    assert.equal(await current(page),'month-'+key);
    assert.equal(await page.locator('.current :is(.press-date,.issue-toggle,.event)').count(),0);
    await wheel(105,id,'1');
    assert.equal(await page.locator('main').getAttribute('data-turn'),'logo-burst');
    await checkBeat(id,1);
    if (m===8) {
      await touch('touchStart',290,480);
      await touch('touchMove',205,485);
      await page.waitForSelector('.current .event.inserting');
      assert.equal(await page.locator('.peeking').count(),0);
      await touch('touchCancel');
      assert.equal(await page.locator('.current .inserting').count(),0);
      assert.equal(await page.locator('.current').getAttribute('data-beat'),'1');
      await page.waitForSelector('.current .departing',{state:'detached'});
      assert.equal(await page.locator('.current .event:visible').count(),1);
      await touch('touchStart',290,490);
      await touch('touchMove',270,390);
      await touch('touchMove',270,172);
      await touch('touchEnd');
    } else if (m===9) {
      await page.mouse.move(303,430);
      await page.mouse.down();
      await page.mouse.move(73,432,{steps:5});
      await page.waitForSelector('.current .inserting');
      assert.equal(await page.locator('.peeking').count(),0);
      await page.mouse.up();
    } else {
      await wheel(105,id,'2');
    }
    await checkBeat(id,2);
    if (m===7) {
      await touch('touchStart',245,620);
      await touch('touchMove',248,390);
      await page.waitForSelector('#whale-stage.swimming');
      const gap = await page.evaluate(()=>{
        const girl = document.querySelector('.whale-swimmer').getBoundingClientRect();
        return girl.left + girl.width*.1 - document.querySelector('.current').getBoundingClientRect().right;
      });
      assert.ok(Math.abs(gap)<3,'hand follows the page during a vertical drag');
      await touch('touchCancel');
      await page.waitForSelector('#whale-stage.swimming',{state:'detached'});
      assert.equal(await current(page),id);
      assert.equal(await page.locator('.peeking,.leaving').count(),0);
      await wheel(105,'month-08');
      await inspectSwimmer(page,1);
      await ready(page);
      assert.equal(await page.locator('#whale-stage.swimming').count(),0);
      await wheel(-105,id,'2');
      await inspectSwimmer(page,-1);
      await ready(page);
      await wheel(-105,id,'1');
      await page.waitForSelector('.departing',{state:'detached'});
      assert.equal(await page.locator('.current .event:visible').count(),1);
      await page.keyboard.press('ArrowLeft');
      assert.equal(await current(page),'month-07');
      await next(page,id);
      await next(page,id);
      assert.equal(await page.locator('.current').getAttribute('data-beat'),'2');
      await next(page,'month-08');
      await page.waitForSelector('#whale-stage.swimming');
      await page.click('#scroll');
      assert.equal(await page.locator('#whale-stage.swimming,.leaving,.inserting,.departing').count(),0);
      assert.equal(await page.locator('.news-stage .event:visible').count(),12);
      await page.click('#story');
      await ready(page);
    } else {
      const destination = m===12 ? 'starship' : 'month-'+String(m+1).padStart(2,'0');
      await wheel(105,destination);
      if (m===9) {
        const path = await page.evaluate(()=>{
          const s=document.querySelector('.leaving');
          const a=s.getAnimations().find(a=>a.id==='push-left-exit');
          return {turn:document.querySelector('main').dataset.turn,axis:document.querySelector('#webgl-stage').dataset.axis,
            pose:a?.effect.getKeyframes().at(-1).transform};
        });
        assert.equal(path.turn,'push-left');
        assert.equal(path.axis,'x');
        assert.match(path.pose,/translate3d\(-104%, 0px,/);
      }
      await ready(page);
    }
  }
  await phone.detach();
  await page.close();
  console.log('Six two-part news stages, wheel-driven horizontal turns, drag, touch, reversal, whale hand alignment and interruption passed.');
}

async function verifyKinetics(browser) {
  const page = bind(await browser.newPage({locale:'zh-CN',viewport:{width:390,height:844}}));
  await page.goto(url+'?skipIntro=1');
  await page.click('#story');
  const checks = {
    numbers: {'.arc':'trace'},
    'word-duel': {'.duel-you':'openX','.duel-ai':'openX'},
    apps: {'.arc':'trace','.share-line i':'openX'},
    'month-echo': {'.light':'ignite','.filament':'openY','.peak .pulse':'breathe'},
    clock: {'.rhythm .trace':'trace','.comet':'comet','.beacon':'sonar','.tower':'openY'},
    heatmap: {'.heatmap-svg rect':'wave','.focus':'sonar'},
    persona: {'.constellation':'ignite','.orb':'radiant','.disc':'levitate'},
    models: {'.arc':'trace','.share-line i':'openX'},
    crowns: {'.arc':'trace','.share-line i':'openX','.crown':'coronation'}
  };
  const motions = new Set();
  const visual = new Set();
  const ids = await page.locator('.slide').evaluateAll(nodes=>nodes.map(el=>el.id));
  for (const id of ids.slice(1)) {
    // Read the initial animation state in the same task, before a fast compositor
    // can complete a short entrance. Subsequent turns also exercise interruption.
    const state = await page.evaluate(({id,checks})=>{
      const $ = sel=>document.querySelector(sel);
      if ($('.current.news-stage[data-beat="1"]')) $('#next').click();
      $('#next').click();
      const s = $('.current');
      const style = s.dataset.transition;
      const entering = s.getAnimations().find(a=>a.id===style+'-enter');
      const leaving = $('.leaving')?.getAnimations().find(a=>a.id===style+'-exit');
      const track = {};
      if (s.querySelector('.sparkline')) {
        checks['.sparkline .trace']='trace';
        checks['.bar']='openX';
        if (s.dataset.layout==='orbital-ring') checks['.month-ring .segment']='ringSegment';
        if (s.dataset.layout==='wave-sprint') checks['.sparkline .beacon']='sonar';
      }
      if (s.matches('.reader-page,.news-stage')) {
        const marks = [...s.querySelectorAll('.hl')].filter(m=>m.getClientRects().length);
        track.marker = marks.length>0 && marks.every(m=>m.getAnimations({subtree:true}).some(a=>a.animationName==='highlight'));
        if (s.matches('.reader-page') && /^(month|news)-0[1-6]$/.test(id)) {
          const photo = s.querySelector('.reader-copy[data-edition=zh] .news-hero');
          if (['01','02','03','04','05'].includes(id.slice(-2))) {
            track.photo = photo?.dataset.photo===id.slice(-2) &&
              getComputedStyle(photo,'::before').animationName==='pan' &&
              getComputedStyle(photo,'::before').backgroundSize==='contain';
          } else {
            track.wordmarks = !photo && s.querySelectorAll('.press-brands .brand').length>=2;
          }
        }
      }
      for (const logo of s.querySelectorAll('.brand[data-brand]')) {
        const key = logo.dataset.brand;
        const shape = document.getElementById('brand-'+key);
        track['logo-'+key] = !!shape?.querySelector('path,polygon,circle,image,text') &&
          logo.querySelector('use')?.getAttribute('href')==='#brand-'+key;
      }
      for (const [selector,anim] of Object.entries(checks)) {
        const el = s.querySelector(selector);
        track[selector] = el?.getAnimations({subtree:true}).some(a=>a.animationName===anim);
      }
      const effects = s.getAnimations({subtree:true}).map(a=>a.effect);
      const props = [...new Set(effects.flatMap(effect=>effect.getKeyframes().flatMap(k=>Object.keys(k))))];
      const heat = [...s.querySelectorAll('.heatmap-svg rect')].map(r=>r.getAnimations()[0]?.effect.getTiming().delay);
      return {id:s.id,style,turn:$('main').dataset.turn,duration:entering?.effect.getTiming().duration,
        enter:entering?.effect.getKeyframes().map(k=>k.transform),exit:leaving?.effect.getKeyframes().map(k=>k.transform),
        leaving:document.querySelectorAll('.leaving').length,track,props,heat,
        effect:$('#transition-stage').dataset.effect, news:s.matches('.reader-page'),
        rollingRadar:!!s.querySelector('.ban-radar .reel'),
        claudeUsed:s.querySelector('.ban-radar')?.dataset.claudeUsed==='true'};
    },{id,checks:checks[id]||{}});
    assert.equal(state.id,id);
    assert.equal(state.leaving,1,id+' left a ghost slide');
    assert.equal(state.style,state.turn);
    assert.ok(state.duration>=520 && state.duration<=(state.turn==='whale-push-left'?1120:780),id+' turn duration');
    assert.ok(state.enter?.length>=2 && state.exit?.length>=2,id+' missing WAAPI turn');
    assert.ok(state.enter.at(-1)==='none',id+' final transform');
    if (state.turn==='deck-3d') assert.match(state.exit.join(' '),/rotateY\(-58deg\)/);
    if (state.turn==='warp-zoom') {
      assert.match(state.enter.join(' '),/scale\(0\.86\)/);
      assert.match(state.exit.join(' '),/scale\(1\.14\)/);
    }
    if (id==='models' && state.claudeUsed) assert.ok(state.rollingRadar,'Claude radar did not roll');
    if (id==='heatmap') {
      assert.equal(state.heat.length,365);
      assert.ok(new Set(state.heat).size>100,'expected a staggered diagonal wave');
    }
    if (state.turn==='iris-bloom') {
      assert.equal(state.effect,state.turn);
      if (!visual.has(state.turn)) {
        await page.waitForFunction(() => {
          const c = document.querySelector('#transition-stage');
          if (!c.dataset.effect) return false;
          const ctx = c.getContext('2d');
          const data = ctx.getImageData(0,0,c.width,c.height).data;
          let clear = 0, ink = 0;
          for (let i=3;i<data.length;i+=28) {
            if (data[i]>64) ink++;
            if (data[i]===0) clear++;
          }
          return ink>data.length/380 && clear>data.length/380;
        });
        visual.add(state.turn);
        await ready(page);
        assert.equal(await page.locator('#transition-stage').evaluate(el=>el.width*el.height),1);
      }
    } else assert.equal(state.effect,undefined);
    if (id==='month-echo') {
      // A pointer parked over a translating column can leave it before the
      // brightness transition finishes. Hover its fixed month label at rest.
      await ready(page);
      const beam = page.locator('.current .string.peak > b');
      await beam.hover();
      await page.waitForFunction(()=>+getComputedStyle(document.querySelector('.current .string.peak .filament'),'::after').opacity>.9);
    }
    if (/^month-\d\d$/.test(id) && !state.news) assert.ok(state.track['.sparkline .trace'],id+' missing daily sparkline');
    for (const [el,running] of Object.entries(state.track)) assert.equal(running,true,id+' '+el+' did not animate');
    const allowed = ['offset','easing','composite','computedOffset','opacity','transform','strokeDashoffset'];
    assert.deepEqual(state.props.filter(k=>!allowed.includes(k)),[],id+' animates a layout property');
    motions.add(state.turn);
  }
  assert.deepEqual([...motions].sort(),['deck-3d','iris-bloom','logo-burst','push-left','push-up','warp-zoom','whale-push-left']);
  await ready(page);
  const cancelled = await page.evaluate(()=>{
    const $ = selector=>document.querySelector(selector);
    $('#previous').click();
    $('#previous').click();
    $('#previous').click();
    $('#previous').click();
    const start = [$('.current').id,$('#transition-stage').dataset.effect];
    $('#previous').click();
    const effects = document.querySelectorAll('#transition-stage[data-effect],.peeking,.swimming').length;
    $('#previous').click();
    const restarted = !!$('.current .constellation').getAnimations().find(a=>a.animationName==='ignite');
    return {start,effects,restarted};
  });
  assert.deepEqual(cancelled,{start:['crowns','iris-bloom'],effects:0,restarted:true});
  await page.emulateMedia({reducedMotion:'reduce'});
  await ready(page);
  await page.waitForFunction(()=>!document.getAnimations().length);
  const clean = await page.evaluate(()=>{
    const $ = selector=>document.querySelector(selector);
    $('#previous').click();
    return [$('.current').id,document.querySelectorAll('.leaving,.peeking,.digit-tray,main[data-turn],#transition-stage[data-effect],#webgl-stage.live').length,
      getComputedStyle($('#transition-stage')).display,document.getAnimations().length];
  });
  assert.deepEqual(clean,['mixtape',0,'none',0]);
  await page.close();
  console.log('Seven directional turns, iris pixels, chart entrances, interrupted replay and clean cancellation passed.');
}

async function verifyFallbacks(browser) {
  for (const webgl1 of [true,false]) {
    const p = bind(await browser.newPage({viewport:{width:390,height:844},locale:'en-US'}));
    await p.addInitScript(enabled=>{
      const get = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function(kind,...args){
        if (kind==='webgl2' || (!enabled && kind==='webgl')) return null;
        return get.call(this,kind,...args);
      };
    },webgl1);
    await p.goto(url+'?skipIntro=1');
    await p.click('#story');
    assert.equal(await p.locator('html').getAttribute('data-language'),'zh');
    assert.doesNotMatch(await p.locator('.toolbar').innerText(),/[A-Za-z]/);
    assert.doesNotMatch(await p.locator('#cover').innerText(),/WRAPPED/i);
    assert.equal(await p.locator('#language').count(),1);
    assert.doesNotMatch(await p.locator('script').last().textContent(),/pixel-dissolve|mosaic|pixelated/i);
    if (webgl1) await inspectGPU(p,'webgl');
    else assert.equal(await p.locator('#webgl-stage.live').count(),0);
    await next(p,'opening');
    await next(p,'numbers');
    await p.waitForSelector('#numbers .digit-tray');
    await p.close();
  }
  assert.deepEqual(problems,[]);
  console.log('Reduced motion, WebGL1, no-GPU fallback and browser language passed. Zero JS errors or external requests.');
}

(async()=>{
  const browser = await chromium.launch({channel:'chrome',headless:true});
  try { await verifyMotion(browser); await verifyBeats(browser); await verifyKinetics(browser); await verifyFallbacks(browser); }
  finally { await browser.close(); }
})().catch(e=>{console.error(e,problems);process.exitCode=1;});
