(() => {
  'use strict';
  const $ = selector => document.querySelector(selector);
  const root = document.documentElement;
  const slides = Array.from(document.querySelectorAll('.slide'));
  const monthLinks = Array.from(document.querySelectorAll('.jumps button'));
  const params = new URLSearchParams(location.search);
  const card = params.get('card');
  const full = params.get('edition') === 'full';
  const feature = full && card?.match(/^month-\d\d$/) && document.getElementById(card);
  const target = feature || slides.find(slide => slide.id === card);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const theater = $('#intro-theater');
  const studioModal = $('#studio-modal');
  const swatModal = $('#swat-modal');
  let cardPreviewModal;
  const isOpen = el => !!el?.hasAttribute('open');
  const modalOpen = () => isOpen(theater) || isOpen(studioModal) || isOpen(swatModal) || isOpen(cardPreviewModal);
  function openDialog(el) {
    if (isOpen(el)) return;
    try {
      if (typeof el.showModal === 'function') el.showModal();
    } catch {}
    if (!isOpen(el)) {
      el.classList.add('dialog-fallback');
      el.setAttribute('open', '');
      el.querySelector('button')?.focus();
    }
  }
  function closeDialog(el) {
    try {
      if (typeof el.close === 'function') el.close();
    } catch {}
    el.removeAttribute('open');
    el.classList.remove('dialog-fallback');
    if (el === theater) root.classList.remove('intro-pending');
  }
  const flip = $('.flip-card');
  const spring = 'cubic-bezier(0.22, 1, 0.36, 1)';
  const main = $('main');
  const stage = $('#webgl-stage');
  let flight;
  let index = 0, preferred = -1;
  let story = false;
  let introFrame = 0;
  let exitMotion, enterMotion, curtainMotion, observer, preflight;
  const active = new Map();
  const nearby = new Set();
  const fitted = new WeakMap();
  let geometry;
  let lastWidth = root.clientWidth;
  let lastLandscape = window.innerWidth > window.innerHeight;

  // Keep the artwork's coordinate system fixed. Only size it on entry and resize.
  function sizeArt() {
    const w = root.clientWidth;
    const h = window.innerHeight;
    if (isOpen(theater)) return;
    lastWidth = w;
    lastLandscape = w > h;
    const nav = $('nav').offsetHeight;
    const pager = $('.pager').offsetHeight;
    const available = h - nav - pager;
    const column = !story && !target && w >= 960 ? w/2 : w;
    const z = target ? Math.min(w/480, h/640)
      : story ? Math.min(column/480, available/640, 1.6) : Math.min(column/480, 1.26);
    const length = story || target ? Math.min(900, Math.max(640, available/z))
      : Math.min(828, Math.max(706, available/z));
    root.style.setProperty('--nav', nav + 'px');
    root.style.setProperty('--z', z);
    root.style.setProperty('--h', length + 'px');
    geometry = [z, length, story, root.dataset.language].join('/');
    flight?.resize();
    fitText([target || slides[index], ...active.keys(), ...nearby]);
    fitCardSlots();
    const hm = $('#heatmap');
    if (hm && (hm.classList.contains('seen') || hm.classList.contains('onstage') || hm === target)) {
      paintActivityPulse(hm, true);
    }
  }

  // Batch reads before writes. No geometry reads in the animation callbacks.
  function fitText(cards) {
    cards = [...new Set(cards)].filter(s => fitted.get(s) !== geometry);
    for (const slide of cards) {
      slide.classList.remove('compact');
      slide.querySelector('article').style.removeProperty('font-size');
      fitted.set(slide, geometry);
      for (const number of slide.querySelectorAll('.duel-side strong')) {
        number.style.removeProperty('font-size');
      }
    }
    const crowded = slide => {
      const content = slide.querySelector('.content');
      if (content.scrollHeight > content.clientHeight + 1 ||
          content.scrollWidth > content.clientWidth + 2) return true;
      return Array.from(content.querySelectorAll('.face')).some(el => el.scrollHeight > el.clientHeight + 1);
    };
    const dense = cards.filter(crowded);
    dense.forEach(s => s.classList.add('compact'));
    let smaller = dense;
    for (const size of [16,15,14,13,12,11]) {
      smaller = smaller.filter(crowded);
      if (!smaller.length) break;
      smaller.forEach(s => s.querySelector('article').style.fontSize = size+'px');
    }
    // The counters are unbreakable during their digit animation. Fit the final label first.
    for (const slide of cards) {
      for (const number of slide.querySelectorAll('.duel-side strong')) {
        const counter = number.querySelector('.counter');
        if (!counter || !number.clientWidth) continue;
        const width = counter.scrollWidth + (number.querySelector('small')?.offsetWidth || 0) + 8;
        if (width > number.clientWidth) {
          const px = parseFloat(getComputedStyle(number).fontSize);
          number.style.fontSize = Math.floor(px * number.clientWidth / width) + 'px';
        }
      }
    }
  }

  // Explicit language travels with a shared URL. System locale never chooses
  // an edition on the reader's behalf. Only renderer-owned strings change.
  const languageButton = $('#language');
  const sourceText = new WeakMap();
  const activeFlash = new WeakMap();
  function localize(container) {
    const english = root.dataset.language === 'en';
    for (const el of container.querySelectorAll('[data-en], [data-en-label], [data-en-title]')) {
      // Chinese already ships in the DOM, including every calendar tooltip.
      if (!english && !sourceText.has(el) && !activeFlash.has(el)) continue;
      if (!sourceText.has(el)) sourceText.set(el, {
        text: el.hasAttribute('data-en') ? el.textContent : '',
        label: el.getAttribute('aria-label'), title: el.getAttribute('title')
      });
      const zh = sourceText.get(el);
      if (el.hasAttribute('data-en')) {
        const flash = activeFlash.get(el);
        el.textContent = flash ? (english ? flash.en : flash.zh) : (english ? el.dataset.en : zh.text);
      }
      if (el.dataset.enLabel) {
        const lbl = english ? el.dataset.enLabel : zh.label;
        if (lbl != null) el.setAttribute('aria-label', lbl);
        else el.removeAttribute('aria-label');
      }
      const tooltip = el.dataset.enTitle || (zh.title && zh.title===zh.label && el.dataset.enLabel);
      if (tooltip) {
        const tip = english ? tooltip : zh.title;
        if (tip != null) el.setAttribute('title', tip);
        else el.removeAttribute('title');
      }
    }
  }
  let refreshFamiliesUI = () => {};
  let resetFamiliesTransient = () => {};
  let refreshMixtapeUI = () => {};
  let resetMixtapeTransient = () => {};
  let refreshCrewUI = () => {};
  let refreshHeatmapUI = () => {};
  function setLanguage(requested) {
    const previous = root.dataset.language;
    const english = requested === 'en';
    root.dataset.language = english ? 'en' : 'zh';
    root.lang = english ? 'en' : 'zh-CN';
    languageButton.title = english ? 'Switch to Chinese' : '切换到英语';
    languageButton.setAttribute('aria-label',languageButton.title);
    languageButton.querySelector('span').textContent = english ? 'English' : '中文';
    if (previous !== root.dataset.language) localize(document);
    showSide(flip.getAttribute('aria-pressed') === 'true');
    const cc = $('#share-card .collector-card');
    if (cc) setCollectorFlipped(cc.dataset.flipped === 'true');
    fitCardSlots();
    refreshFamiliesUI();
    refreshMixtapeUI();
    refreshCrewUI();
    refreshHeatmapUI();
  }
  setLanguage(params.get('lang') || document.body.dataset.defaultLang);

  // Swap a month card with its full bilingual news dispatch in-place.
  function swapEdition(slide) {
    const template = document.getElementById('edition-'+slide.id);
    if (!template) return;
    const article = slide.querySelector('article');
    const previous = Array.from(article.children);
    article.replaceChildren(template.content);
    template.content.replaceChildren(...previous);
    const reading = slide.classList.toggle('reader-page');
    if (reading) {
      slide.dataset.savedLayout = slide.dataset.layout || '';
      slide.dataset.layout = template.dataset.layout;
    } else if (slide.dataset.savedLayout) {
      slide.dataset.layout = slide.dataset.savedLayout;
    }
    slide.classList.remove('compact');
    article.style.removeProperty('font-size');
    fitted.delete(slide);
    localize(slide);
  }

  function pickTheme(name) {
    const fin = $('#finale');
    if (!fin) return;
    fin.dataset.swatch = name;
    document.querySelectorAll('.themes button').forEach(b => {
      b.setAttribute('aria-pressed', String(name === b.dataset.theme));
    });
  }
  function fitCardSlots() {
    const card = $('#share-card .collector-card.card-plate-mode');
    if (!card) return;
    for (const el of card.querySelectorAll('.cc-slot')) {
      if (el.classList.contains('cc-qr-slot')) continue;
      const base = parseFloat(el.dataset.baseFs || el.style.getPropertyValue('--fs'));
      if (!base) continue;
      if (!el.dataset.baseFs) el.dataset.baseFs = String(base);
      const isPair = el.classList.contains('cc-slot-pair');
      el.style.setProperty('--fit', '1');
      let fit = 1;
      const minFit = Math.max(0.28, Math.min(0.45, 9 / base));
      const measureRatio = () => {
        if (isPair) {
          const a = el.querySelector('.cc-pair-a');
          const b = el.querySelector('.cc-pair-b');
          const cs = getComputedStyle(el);
          const gapPx = parseFloat(cs.columnGap || cs.gap) || 0;
          const need = Math.max(el.scrollWidth, (a ? a.scrollWidth : 0) + (b ? (gapPx + b.scrollWidth) : 0));
          const avail = el.clientWidth;
          return avail && need > avail ? avail / need : 0;
        }
        const tEl = el.querySelector('.cc-btext') || el;
        return tEl.clientWidth && tEl.scrollWidth > tEl.clientWidth ? tEl.clientWidth / tEl.scrollWidth : 0;
      };
      for (let i = 0; i < 14; i++) {
        const ratio = measureRatio();
        if (!ratio) break;
        const next = Math.max(minFit, fit * ratio * 0.96);
        if (Math.abs(next - fit) < 0.002) break;
        fit = next;
        el.style.setProperty('--fit', fit.toFixed(4));
        if (fit <= minFit) break;
      }
    }
    const backDefaults = [['.cc-back-meta', 11.8], ['.cc-back-title', 18.2], ['.cc-back-sig', 11.2]];
    for (const [sel, base] of backDefaults) {
      const el = card.querySelector(sel);
      if (!el) continue;
      el.style.setProperty('--fs', String(base));
      let cur = base;
      for (let i = 0; i < 12 && el.clientWidth && el.scrollWidth > el.clientWidth + 1; i++) {
        cur = Math.max(8, cur * (el.clientWidth / el.scrollWidth) * 0.96);
        el.style.setProperty('--fs', cur.toFixed(2));
      }
    }
  }
  function setCollectorFlipped(back) {
    const sc = $('#share-card');
    const cc = sc?.querySelector('.collector-card');
    if (!cc) return;
    const isBack = !!back;
    const en = root.dataset.language === 'en';
    cc.dataset.flipped = String(isBack);
    cc.setAttribute('aria-pressed', String(isBack));
    cc.setAttribute('aria-label', en
      ? (isBack ? 'Click to flip to card front' : 'Click to flip to card back')
      : (isBack ? '点击翻回正面' : '点击翻看卡背'));
    cc.querySelector('.cc-front')?.setAttribute('aria-hidden', String(isBack));
    cc.querySelector('.cc-back')?.setAttribute('aria-hidden', String(!isBack));
    const flipBtn = sc.querySelector('[data-card-flip]');
    if (flipBtn) {
      flipBtn.setAttribute('aria-pressed', String(isBack));
      const tip = en ? (isBack ? 'Flip to card front' : 'Flip to 3D card back') : (isBack ? '翻回珍藏卡正面' : '翻看 3D 卡背');
      flipBtn.setAttribute('title', tip);
      const lbl = flipBtn.querySelector('[data-flip-label]');
      if (lbl) lbl.textContent = en ? (isBack ? 'Front' : 'Back') : (isBack ? '正面' : '卡背');
    }
    const dlLbl = sc.querySelector('[data-card-download] [data-dl-label]');
    if (dlLbl) dlLbl.textContent = en ? (isBack ? 'Save Back' : 'Download') : (isBack ? '下载卡背' : '下载卡片');
  }
  function showSide(back) {
    if (!flip) return;
    flip.setAttribute('aria-pressed', String(back));
    $('.side-a')?.setAttribute('aria-hidden', String(back));
    $('.side-b')?.setAttribute('aria-hidden', String(!back));
    const backEn = flip.dataset.backEn || 'See the first favorite';
    const backZh = flip.dataset.backZh || '看看第一个偏爱';
    const lbl = $('.flip-toggle span');
    if (lbl) lbl.textContent = root.dataset.language==='en'
      ? (back ? 'Back to the first question' : backEn)
      : (back ? '回到第一句提问' : backZh);
  }
  pickTheme(['red', 'green'].includes(params.get('theme')) ? params.get('theme') : 'blue');
  showSide(params.get('side') === 'B');
  setCollectorFlipped(params.get('side') === 'B');
  let resizeFrame;
  addEventListener('resize', () => {
    // Ignore mobile browser chrome height-only resizes in Panorama mode to prevent multi-screen jumps.
    if (!story && !target && root.clientWidth === lastWidth && (window.innerWidth > window.innerHeight) === lastLandscape) {
      return;
    }
    const anchor = !story && !target ? slides[index] : null;
    cancelAnimationFrame(resizeFrame);
    resizeFrame = requestAnimationFrame(() => {
      sizeArt();
      if (anchor) anchor.scrollIntoView({behavior: 'auto', block: 'start'});
    });
  });
  function onMediaChange(mq, handler, once = false) {
    if (!mq) return;
    if (mq.addEventListener) mq.addEventListener('change', handler, once ? {once: true} : undefined);
    else if (mq.addListener) mq.addListener(handler);
  }
  function offMediaChange(mq, handler) {
    if (!mq) return;
    if (mq.removeEventListener) mq.removeEventListener('change', handler);
    else if (mq.removeListener) mq.removeListener(handler);
  }
  let dprMedia;
  function watchDpr() {
    offMediaChange(dprMedia, onDprChange);
    dprMedia = matchMedia('(resolution: ' + (window.devicePixelRatio || 1) + 'dppx)');
    onMediaChange(dprMedia, onDprChange, true);
  }
  function onDprChange() {
    flight?.resize();
    watchDpr();
  }
  watchDpr();
  document.fonts.ready.then(() => {
    for (const s of slides) fitted.delete(s);
    sizeArt();
  });
  // --- v8.1 Original Studio Canvas Engine (Starlight Activity Pulse) ---
  function paintActivityPulse(slide, staticEnd = false) {
    const canvas = slide?.querySelector('.wave-canvas');
    const dataEl = slide?.querySelector('.wave-data');
    if (!canvas || !dataEl) return;
    let payload;
    try { payload = JSON.parse(dataEl.textContent || 'null'); } catch { return; }
    const daily = payload?.daily || [];
    if (!daily.length) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const tipEl = slide.querySelector('.pulse-tip');
    const W = canvas.clientWidth || 400, H = canvas.clientHeight || 126;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    const dayOf = s => Math.round(Date.parse(s + 'T00:00:00Z') / 86400000);
    const d0 = dayOf(daily[0].day), d1 = dayOf(daily[daily.length - 1].day);
    const span = Math.max(14, d1 - d0 + 1);
    const byOffset = new Map(daily.map(d => [dayOf(d.day) - d0, d]));
    const peak = daily.reduce((a, b) => (b.prompts > a.prompts ? b : a), daily[0]);
    const padL = 10, padR = 10, padT = 18, baseY = H - 26;
    const usableW = W - padL - padR;
    const maxUp = Math.max(24, baseY - padT);
    const bars = [];
    for (let i = 0; i < span; i++) {
      const rec = byOffset.get(i);
      if (!rec) continue;
      const x = padL + (span === 1 ? usableW / 2 : (i / (span - 1)) * usableW);
      const ratio = rec.prompts / Math.max(1, peak.prompts);
      const h = Math.max(4, Math.pow(ratio, 0.72) * maxUp);
      bars.push({ x, h, ratio, day: rec.day, prompts: rec.prompts, isPeak: rec.day === peak.day });
    }
    const barW = Math.max(2, Math.min(5.5, (usableW / Math.max(20, span)) * 0.72));
    // Build month labels along the active span (adaptive gap so Feb->Mar never skips 3月/MAR)
    const monthMarks = [];
    let lastM = '';
    const mShort = ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'];
    const minMonthGap = Math.max(22, Math.min(32, usableW / 14.5));
    for (let i = 0; i < span; i++) {
      const dt = new Date((d0 + i) * 86400000);
      const mk = dt.getUTCFullYear() + '-' + dt.getUTCMonth();
      if (mk !== lastM) {
        lastM = mk;
        const x = padL + (span === 1 ? usableW / 2 : (i / (span - 1)) * usableW);
        if (!monthMarks.length || x - monthMarks[monthMarks.length - 1].x >= minMonthGap) {
          monthMarks.push({ x, m: dt.getUTCMonth() });
        }
      }
    }
    const draw = (prog, pointed) => {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, W, H);
      // Horizon + subtle observatory altitude lines
      ctx.strokeStyle = 'rgba(140, 236, 255, .14)';
      ctx.lineWidth = 1;
      for (const f of [0.33, 0.66]) {
        const gy = baseY - maxUp * f;
        ctx.beginPath(); ctx.setLineDash([3, 5]); ctx.moveTo(padL, gy); ctx.lineTo(W - padR, gy); ctx.stroke();
      }
      ctx.setLineDash([]);
      ctx.strokeStyle = 'rgba(140, 236, 255, .28)';
      ctx.beginPath(); ctx.moveTo(padL, baseY + 0.5); ctx.lineTo(W - padR, baseY + 0.5); ctx.stroke();
      // Subtle soft mountain silhouette glow under active waveform
      if (bars.length > 2) {
        const grad = ctx.createLinearGradient(0, padT, 0, baseY);
        grad.addColorStop(0, 'rgba(110, 231, 183, .22)');
        grad.addColorStop(1, 'rgba(110, 231, 183, .01)');
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.moveTo(bars[0].x, baseY);
        for (const b of bars) ctx.lineTo(b.x, baseY - b.h * prog);
        ctx.lineTo(bars[bars.length - 1].x, baseY);
        ctx.closePath();
        ctx.fill();
      }
      // Spectrum stems + soft reflection
      for (const b of bars) {
        const bh = b.h * prog;
        const active = pointed === b;
        const col = active ? '#ff8b6a' : (b.isPeak ? '#ffe47a' : (b.ratio > 0.55 ? '#7cf3c2' : '#6cdcff'));
        ctx.fillStyle = col;
        ctx.globalAlpha = pointed && !active ? 0.36 : (b.isPeak || active ? 1 : 0.86);
        ctx.beginPath();
        ctx.roundRect(b.x - barW / 2, baseY - bh, barW, bh, barW / 2);
        ctx.fill();
        // Mirror echo below horizon
        ctx.globalAlpha = pointed && !active ? 0.08 : 0.24;
        const refH = Math.min(12, bh * 0.24);
        ctx.beginPath();
        ctx.roundRect(b.x - barW / 2, baseY + 2, barW, refH, barW / 2);
        ctx.fill();
        // Peak golden 4-point star beacon
        if (b.isPeak && prog > 0.85) {
          ctx.globalAlpha = 1;
          const sy = baseY - bh - 5;
          ctx.fillStyle = '#ffe994';
          ctx.beginPath();
          ctx.moveTo(b.x, sy - 6); ctx.lineTo(b.x + 2, sy - 2); ctx.lineTo(b.x + 6, sy);
          ctx.lineTo(b.x + 2, sy + 2); ctx.lineTo(b.x, sy + 6); ctx.lineTo(b.x - 2, sy + 2);
          ctx.lineTo(b.x - 6, sy); ctx.lineTo(b.x - 2, sy - 2); ctx.closePath(); ctx.fill();
        }
      }
      ctx.globalAlpha = 1;
      // Hover crosshair
      if (pointed) {
        ctx.strokeStyle = 'rgba(255, 198, 128, .65)';
        ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(pointed.x, padT - 4); ctx.lineTo(pointed.x, baseY + 12); ctx.stroke();
      }
      // Month labels along bottom
      const en = root.dataset.language === 'en';
      ctx.fillStyle = 'rgba(206, 232, 255, .72)';
      ctx.font = '600 10px -apple-system, BlinkMacSystemFont, sans-serif';
      ctx.textAlign = 'left';
      for (const mk of monthMarks) {
        const txt = en ? mShort[mk.m] : `${mk.m + 1}月`;
        const lx = Math.min(W - 26, mk.x);
        ctx.fillText(txt, lx, H - 4);
      }
    };
    const nearestBar = mx => {
      let best = null, bestD = 18;
      for (const b of bars) {
        const d = Math.abs(b.x - mx);
        if (d < bestD) { bestD = d; best = b; }
      }
      return best;
    };
    const defaultTip = () => root.dataset.language === 'en' ? 'Scrub spectrum for any day' : '滑动声波查看任意一天';
    const syncPulseTip = b => {
      if (!tipEl) return;
      const en = root.dataset.language === 'en';
      tipEl.textContent = b
        ? (en ? `${b.day.slice(5)} · ${b.prompts.toLocaleString()} msgs` : `${b.day.slice(5)} · ${b.prompts.toLocaleString()} 条`)
        : defaultTip();
    };
    const prevPointedDay = canvas._pulse?.pointed?.day || null;
    const restoredPointed = prevPointedDay ? (bars.find(b => b.day === prevPointedDay) || null) : null;
    canvas._pulse = { W, bars, draw, nearestBar, syncPulseTip, pointed: restoredPointed };
    refreshHeatmapUI = () => {
      const st = canvas._pulse;
      if (!st) return;
      st.draw(1, st.pointed);
      st.syncPulseTip(st.pointed);
    };
    if (!canvas.dataset.bound) {
      canvas.dataset.bound = '1';
      const onMove = ev => {
        const st = canvas._pulse;
        if (!st) return;
        const r = canvas.getBoundingClientRect();
        const mx = (ev.clientX - r.left) * (st.W / (r.width || st.W));
        const b = st.nearestBar(mx);
        st.pointed = b;
        st.draw(1, b);
        st.syncPulseTip(b);
      };
      canvas.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') onMove(e); });
      canvas.addEventListener('click', onMove);
      canvas.addEventListener('pointerleave', () => {
        const st = canvas._pulse;
        if (!st) return;
        st.pointed = null;
        st.draw(1, null);
        st.syncPulseTip(null);
      });
    }
    if (staticEnd || reduced.matches) return draw(1, restoredPointed);
    const t0 = performance.now();
    const anim = now => {
      const p = Math.min(1, (now - t0) / 860);
      draw(1 - Math.pow(1 - p, 3), null);
      if (p < 1) requestAnimationFrame(anim);
    };
    requestAnimationFrame(anim);
  }

  function paintSlideCanvases(slide, staticEnd = false) {
    if (!slide) return;
    if (slide.id === 'heatmap') paintActivityPulse(slide, staticEnd);
  }

  // Interactive Longest Chat daily bar highlight (hover / click readout)
  const mixtapeSlide = $('#mixtape');
  if (mixtapeSlide) {
    const mtBars = mixtapeSlide.querySelector('.mt-bars');
    const mtCols = Array.from(mixtapeSlide.querySelectorAll('.mt-col'));
    const mtTip = mixtapeSlide.querySelector('.mt-days-tip');
    let lockedCol = null, hoverCol = null;

    const syncMixtape = () => {
      const en = root.dataset.language === 'en';
      const active = hoverCol || lockedCol;
      for (const col of mtCols) {
        col.classList.toggle('is-active', col === active);
        col.classList.toggle('is-dim', !!active && col !== active);
        col.setAttribute('aria-pressed', String(col === lockedCol));
      }
      if (!mtTip) return;
      if (active) {
        const d = active.dataset.day || '';
        const p = active.dataset.prompts || '0';
        const pct = active.dataset.pct || '0';
        mtTip.textContent = en ? `${d} · ${p} turns (${pct}%)` : `${d} · ${p} 轮（占 ${pct}%）`;
        mtTip.classList.add('is-live');
      } else {
        mtTip.textContent = en ? (mtTip.dataset.defaultEn || '') : (mtTip.dataset.defaultZh || '');
        mtTip.classList.remove('is-live');
      }
    };

    refreshMixtapeUI = syncMixtape;
    resetMixtapeTransient = () => {
      hoverCol = null;
      lockedCol = null;
      syncMixtape();
    };

    mtCols.forEach(col => {
      col.addEventListener('pointerenter', e => {
        if (e.pointerType !== 'mouse') return;
        hoverCol = col;
        syncMixtape();
      });
      col.addEventListener('click', e => {
        e.stopPropagation();
        lockedCol = lockedCol === col ? null : col;
        hoverCol = null;
        syncMixtape();
      });
    });
    mtBars?.addEventListener('pointerleave', () => {
      if (!hoverCol) return;
      hoverCol = null;
      syncMixtape();
    });
    mixtapeSlide.addEventListener('click', e => {
      if (!e.target.closest('.mt-col') && (lockedCol || hoverCol)) {
        lockedCol = null;
        hoverCol = null;
        syncMixtape();
      }
    });
  }

  // Cross-model teamwork highlight
  const crewBoard = $('.crew-board');
  if (crewBoard) {
    const crewRows = Array.from(crewBoard.querySelectorAll('.crew-row'));
    const cLine = $('.crew-line');
    let lockedCrew = null, hoverCrew = null, crewTouched = false;
    const syncCrew = () => {
      const activeCrew = hoverCrew || lockedCrew;
      crewRows.forEach(r => r.classList.toggle('is-active', r === activeCrew));
      if (!cLine || (!activeCrew && !crewTouched)) return;
      const en = root.dataset.language === 'en';
      if (activeCrew) {
        crewTouched = true;
        const f = activeCrew.dataset.from, t = activeCrew.dataset.to, n = Number(activeCrew.dataset.tasks).toLocaleString();
        cLine.textContent = en ? `Teamwork: ${f} called on ${t} ${n} times` : `跨模型协作：${f} 叫 ${t} 帮忙了 ${n} 次`;
      } else {
        cLine.textContent = en ? (cLine.dataset.defaultEn || '') : (cLine.dataset.defaultZh || '');
      }
    };
    refreshCrewUI = syncCrew;
    crewRows.forEach(r => {
      r.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') { hoverCrew = r; syncCrew(); } });
      r.addEventListener('click', () => { lockedCrew = lockedCrew === r ? null : r; hoverCrew = null; syncCrew(); });
    });
    crewBoard.addEventListener('pointerleave', () => { if (hoverCrew) { hoverCrew = null; syncCrew(); } });
  }

  // Interactive Model Family Shift: legend spotlight toggle & per-bar telemetry readout
  const famSlide = $('#families');
  if (famSlide) {
    const famLegend = famSlide.querySelector('.fam-legend');
    const famChart = famSlide.querySelector('.fam-chart');
    const famKeys = Array.from(famSlide.querySelectorAll('.fam-key'));
    const famSegs = Array.from(famSlide.querySelectorAll('.fam-seg'));
    const famTip = famSlide.querySelector('.fam-tip');
    const famTipDot = famTip?.querySelector('.fam-tip-dot');
    const famTipText = famTip?.querySelector('.fam-tip-text');
    let lockedFam = '', hoveredFam = '', hoverSeg = null, pinnedSeg = null;

    const syncFamilies = () => {
      const en = root.dataset.language === 'en';
      const spot = lockedFam || hoveredFam || '';
      const activeSeg = hoverSeg || pinnedSeg;
      if (spot) famSlide.dataset.famFocus = spot;
      else delete famSlide.dataset.famFocus;

      for (const btn of famKeys) {
        const f = btn.dataset.family || '';
        btn.setAttribute('aria-pressed', String(!!lockedFam && f === lockedFam));
        btn.classList.toggle('is-spot', !!spot && f === spot);
        btn.classList.toggle('is-dim', !!spot && f !== spot);
      }
      for (const seg of famSegs) {
        const f = seg.dataset.family || '';
        seg.classList.toggle('is-match', !!spot && f === spot);
        seg.classList.toggle('is-dim', !!spot && f !== spot);
        seg.classList.toggle('is-active', seg === activeSeg);
      }
      if (!famTip || !famTipText) return;
      if (activeSeg) {
        const p = en ? (activeSeg.dataset.periodEn || activeSeg.dataset.period) : activeSeg.dataset.period;
        const name = en ? (activeSeg.dataset.familyEn || activeSeg.dataset.family) : (activeSeg.dataset.familyZh || activeSeg.dataset.family);
        const pct = activeSeg.dataset.pct || '0';
        famTipText.textContent = `${p} · ${name} ${pct}%`;
        famTip.classList.add('is-live');
        famTipDot?.style.setProperty('--dot-c', activeSeg.dataset.color || '#fff');
      } else if (spot) {
        const matches = famSegs.filter(s => s.dataset.family === spot);
        const keyBtn = famKeys.find(b => b.dataset.family === spot);
        const name = en
          ? (keyBtn?.dataset.familyEn || matches[0]?.dataset.familyEn || spot)
          : (keyBtn?.dataset.familyZh || matches[0]?.dataset.familyZh || spot);
        let peak = matches[0] || null;
        for (const m of matches) {
          if (Number(m.dataset.pct) > Number(peak?.dataset.pct || -1)) peak = m;
        }
        const peakTxt = peak
          ? (en ? `Peak ${peak.dataset.periodEn || peak.dataset.period} ${peak.dataset.pct}%`
                : `峰值 ${peak.dataset.period} ${peak.dataset.pct}%`)
          : '';
        famTipText.textContent = en
          ? (peakTxt ? `Spotlight: ${name} · ${peakTxt}` : `Spotlight: ${name}`)
          : (peakTxt ? `已高亮 ${name} · ${peakTxt}` : `已高亮 ${name}`);
        famTip.classList.add('is-live');
        const col = peak?.dataset.color || keyBtn?.style.getPropertyValue('--fam-c') || '#fff';
        famTipDot?.style.setProperty('--dot-c', col);
      } else {
        famTipText.textContent = en ? (famTip.dataset.defaultEn || '') : (famTip.dataset.defaultZh || '');
        famTip.classList.remove('is-live');
        famTipDot?.style.removeProperty('--dot-c');
      }
    };

    refreshFamiliesUI = syncFamilies;
    resetFamiliesTransient = () => {
      hoveredFam = '';
      hoverSeg = null;
      pinnedSeg = null;
      syncFamilies();
    };

    famKeys.forEach(btn => {
      const f = btn.dataset.family || '';
      btn.addEventListener('pointerenter', e => {
        if (e.pointerType !== 'mouse') return;
        hoveredFam = f;
        syncFamilies();
      });
      btn.addEventListener('click', () => {
        famSlide.classList.remove('entering');
        if (lockedFam === f) {
          lockedFam = '';
          hoveredFam = '';
        } else {
          lockedFam = f;
        }
        pinnedSeg = null;
        syncFamilies();
      });
    });
    famLegend?.addEventListener('pointerleave', () => {
      if (!hoveredFam) return;
      hoveredFam = '';
      syncFamilies();
    });

    famSegs.forEach(seg => {
      seg.addEventListener('pointerenter', e => {
        if (e.pointerType !== 'mouse') return;
        hoverSeg = seg;
        syncFamilies();
      });
      seg.addEventListener('pointerleave', e => {
        if (e.pointerType !== 'mouse') return;
        if (hoverSeg === seg) {
          hoverSeg = null;
          syncFamilies();
        }
      });
      const toggleSeg = () => {
        famSlide.classList.remove('entering');
        pinnedSeg = pinnedSeg === seg ? null : seg;
        syncFamilies();
      };
      seg.addEventListener('click', toggleSeg);
      seg.addEventListener('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          toggleSeg();
        }
      });
    });
    famChart?.addEventListener('pointerleave', () => {
      if (!hoverSeg) return;
      hoverSeg = null;
      syncFamilies();
    });
    famSlide.addEventListener('click', e => {
      if (!e.target.closest('.fam-key, .fam-seg') && (pinnedSeg || lockedFam || hoveredFam)) {
        pinnedSeg = null;
        lockedFam = '';
        hoveredFam = '';
        syncFamilies();
      }
    });
    syncFamilies();
  }

  if (target) {
    if (full) swapEdition(target);
    root.classList.add('export');
    target.classList.add('export-target','seen');
    sizeArt();
    fitCardSlots();
    paintSlideCanvases(target, true);
    document.fonts?.ready?.then(() => { fitCardSlots(); paintSlideCanvases(target, true); });
    return;
  }

  // Each digit's final glyph holds its proportional width. The hidden answer is
  // never rewritten while a reel moves, so punctuation and units cannot drift.
  function makeDisplay(el, label) {
    const tray = document.createElement('span');
    tray.className = 'digit-tray';
    tray.setAttribute('aria-hidden', 'true');
    const cells = Array.from(label, ch => {
      const slot = document.createElement('span');
      tray.append(slot);
      if (!/\d/.test(ch)) {
        slot.className = 'literal';
        slot.textContent = ch;
        return {slot};
      }
      slot.className = 'digit-cell';
      const anchor = document.createElement('span');
      anchor.style.visibility = 'hidden';
      anchor.textContent = ch;
      const reel = document.createElement('span');
      reel.className = 'reel';
      reel.textContent = '0\n1\n2\n3\n4\n5\n6\n7\n8\n9\n0\n1\n2\n3\n4\n5\n6\n7\n8\n9';
      slot.append(anchor,reel);
      return {slot,reel,goal:10+Number(ch)};
    });
    el.append(tray);
    el.classList.add('counting');
    return {
      // The short recorder reports a percentage instead of a per-place spin.
      draw(text) {
        const digits = text.padStart(cells.length);
        cells.forEach(({slot,reel}, i) => {
          if (!reel) return;
          slot.style.opacity = digits[i] === ' ' ? 0 : 1;
          reel.style.transform = 'translate3d(0,-'+(Number(digits[i])*100)+'%,0)';
        });
      },
      spin(delay) {
        const drums = cells.filter(c => c.reel);
        drums.forEach(({reel,goal}, j) => {
          const offset = delay + j * 225 / Math.max(1, drums.length - 1);
          reel.animate([
            {transform:'translate3d(0,0,0)'},
            {transform:'translate3d(0,-'+goal*100+'%,0)'}
          ], {duration:1060,delay:offset,fill:'both',easing:'cubic-bezier(.17,.74,.22,1)'});
        });
        const pop = el.animate([
          {transform:'translate3d(0,.22em,0) scale(.86)',opacity:0},
          {transform:'translate3d(0,-.02em,0) scale(1.045)',opacity:1,offset:.66},
          {transform:'none',opacity:1}
        ], {duration:640, delay, easing:'ease-out',fill:'backwards'});
        return pop;
      },
      finish() {
        tray.remove();
        el.classList.remove('counting');
      }
    };
  }
  let percentDisplay;
  const rolling = new Map();
  function settleNumbers(slide) {
    const current = rolling.get(slide);
    if (!current) return;
    cancelAnimationFrame(current.frame);
    for (const [display,pop] of current.displays) {
      pop.cancel();
      display.finish();
    }
    rolling.delete(slide);
  }
  function countUp(slide) {
    if (reduced.matches || rolling.has(slide)) return;
    if (slide.id === 'share-card' && slide.dataset.pack !== 'opened') return;
    const counters = Array.from(slide.querySelectorAll('.counter')).filter(c => c.getClientRects().length);
    if (!counters.length) return;
    const displays = counters.map((c,i) => {
      const display = makeDisplay(c,c.dataset.final);
      return [display,display.spin(Math.min(85, i*14))];
    });
    const entry = {displays, frame:0};
    rolling.set(slide,entry);
    const start = performance.now();
    function frame(now) {
      if (now-start < 1380) entry.frame = requestAnimationFrame(frame);
      else settleNumbers(slide);
    }
    entry.frame = requestAnimationFrame(frame);
  }

  // A single shared canvas uses two passes. All camera projection, depth,
  // turbulence and star stretching happen in GLSL. No textures or downloads.
  function createFlight(canvas) {
    const settings = {alpha:true, antialias:false, depth:false, stencil:false, powerPreference:'high-performance'};
    const gl2 = canvas.getContext('webgl2',settings);
    const gl = gl2 || canvas.getContext('webgl',settings);
    if (!gl) return null;

    const shared = `
      uniform vec2 uView, uLook, uAxis;
      uniform vec3 uNear, uFar;
      uniform float uTime, uTravel, uWarp, uFire, uHush, uLevel;
    `;
    const screen = `
      attribute vec2 aPosition;
      varying vec2 vUv;
      void main(){
        vUv = aPosition * .5 + .5;
        gl_Position = vec4(aPosition, 0., 1.);
      }
    `;
    const veil = `
      varying vec2 vUv;
      float hash(vec2 p){
        vec3 q = fract(vec3(p.xyx) * vec3(.1031,.1030,.0973));
        q += dot(q, q.yzx + 33.33);
        return fract((q.x+q.y)*q.z);
      }
      float noise(vec2 p){
        vec2 i = floor(p), f = fract(p);
        f = f*f*(3.-2.*f);
        return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
                   mix(hash(i+vec2(0,1)),hash(i+1.),f.x), f.y);
      }
      float fbm(vec2 p){
        mat2 spin = mat2(1.57,1.21,-1.21,1.57);
        float f = 0., gain = .54;
        for(int i=0;i<4;i++){
          f += noise(p)*gain;
          p = spin*p + 8.23;
          gain *= .49;
        }
        return f;
      }
      void main(){
        vec2 q = 2.*vUv-1.;
        vec2 p = q - .088*uLook - uAxis*uWarp*.09;
        p.x *= uView.x/uView.y;
        float t = uTime*.17;
        float r = length(p);
        p *= 1. - uWarp*.21;
        float drift = fbm(p*.86 + vec2(-t,.6*t));
        float mist = fbm(p*1.53 + vec2(drift*1.7+t,-.85*t));
        float across = p.x + drift*.38;
        float curve = .29*sin(across*2.45+t) + .27*(mist-.46) - .18;
        float fold = p.y - curve + .32*sin(1.7*across-t*.84);
        float glow = exp(-abs(fold)*5.)*(.42+.68*mist);
        float silk = exp(-abs(fold)*23.) + .58*exp(-abs(fold-.094-.087*drift)*32.);
        float wisps = .54+.46*cos(66.*fold + 14.*drift + 3.*t);
        float edge = smoothstep(.22,1.06,abs(q.x) + abs(q.y)*.31);
        float clearText = .08 + .92*edge;
        float strength = (.15*mist + .28*glow + .17*silk*wisps)*clearText;
        vec3 color = mix(uNear,uFar,clamp(.5+p.x*.34+.32*sin(t+fold*3.),0.,1.));
        float flash = smoothstep(.07,1.,r)*uWarp*(.16+.21*mist);
        strength *= 1.-.98*uFire;
        float beat = pow(.5+.5*cos(1.8*uTime),5.);
        float halo = exp(-3.4*length(p-vec2(0.,.31))) * (.19+.13*beat);
        strength = mix(strength,halo,uHush) + flash;
        float a = min(.84,strength*uLevel);
        gl_FragColor = vec4(color*a, a);
      }
    `;
    const project = `
      attribute vec4 aSeed;
      attribute vec2 aCorner;
      varying vec2 vLocal;
      varying vec3 vColor;
      varying float vAlpha, vBokeh, vSpeed;
      mat2 orbit(float a) { return mat2(cos(a),sin(a),-sin(a),cos(a)); }
      void main(){
        float seed = aSeed.w;
        float aspect = uView.x/uView.y;
        float depth = fract(aSeed.z-uTravel*.118);
        vec3 p = vec3(aSeed.xy * vec2(aspect,1.), .43+depth*8.3);
        p.xz = orbit(-uLook.x*.083)*p.xz;
        p.yz = orbit(-uLook.y*.073)*p.yz;
        p.xy = orbit(.026*sin(uTime*.11)+uLook.x*.018)*p.xy;
        vec2 center = p.xy / p.z;
        vec2 base = center/vec2(aspect,1.);
        // In the launch shot, sparks rise along the edges, leaving the tower clear.
        float life = fract(aSeed.z + uTime*(.065 + .13*seed));
        vec2 ember = vec2(aSeed.x*.17 + .032*sin(uTime*2.+seed*50.), -1.1+life*1.72);
        base = mix(base,ember,uFire);
        vec2 radial = normalize(base*vec2(aspect,1.) + .0001 + uAxis*uWarp*.065);
        vec2 axis = normalize(mix(radial,vec2(.12*sin(seed*17.),1.),uFire)+.00001);
        vec2 side = vec2(-axis.y,axis.x);
        float near = 1.-depth;
        float soft = smoothstep(.965,1.,seed);
        float radius = (.9+1.7*seed+1.9*near*near) * (1.+soft*(2.3+3.4*near));
        radius = mix(radius,1.15+2.9*seed,uFire) * clamp(uView.y/850.,.76,1.8);
        float trail = uWarp*(18.+140.*near*near)*min(1.1,length(base)) * (1.-soft*.85);
        trail += uFire*seed*3.;
        vec2 shift = side*(aCorner.y*radius) + axis*(aCorner.x*(radius+trail)+trail);
        gl_Position = vec4(base + shift*2./uView,0.,1.);
        vLocal = aCorner;
        vSpeed = trail/max(1.,radius);
        vBokeh = soft*(1.-uFire);
        float flicker = .72+.28*sin(seed*455. + uTime*(.85+seed));
        float fade = smoothstep(.008,.13,depth)*(1.-smoothstep(.78,.998,depth));
        fade = mix(fade,smoothstep(.01,.14,life)*(1.-smoothstep(.36,.96,life)),uFire);
        float margin = smoothstep(.27,1.,abs(base.x)+.21*abs(base.y));
        float clean = mix(.21+.79*margin,smoothstep(.30,.72,abs(base.x)),uFire);
        vAlpha = uLevel*fade*flicker*clean*(.69+.62*uWarp)*(1.-.87*vBokeh);
        vAlpha *= mix(1., step(.72,seed),uFire);
        vColor = mix(mix(uNear,uFar,fract(11.88*seed)),vec3(1.),.42+.3*near);
        vColor = mix(vColor,mix(vec3(1.,.23,.06),vec3(1.,.86,.42),seed),uFire);
      }
    `;
    const stars = `
      varying vec2 vLocal;
      varying vec3 vColor;
      varying float vAlpha, vBokeh, vSpeed;
      void main(){
        float d = dot(vLocal,vLocal);
        float light = exp(-d*17.) + .29*exp(-d*3.8);
        float blur = (1.-smoothstep(.52,1.,d))*(.62+.16*smoothstep(.2,.71,d));
        float streak = exp(-abs(vLocal.y)*5.)*(1.-abs(vLocal.x));
        float a = mix(mix(light,streak,smoothstep(0.,4.,vSpeed)),blur,vBokeh)*vAlpha;
        gl_FragColor = vec4(vColor*a,a);
      }
    `;
    const precision = gl.getShaderPrecisionFormat(gl.FRAGMENT_SHADER,gl.HIGH_FLOAT)?.precision ? 'highp' : 'mediump';
    function compile(type, body) {
      const fragment = type === gl.FRAGMENT_SHADER;
      let header = gl2 ? '#version 300 es\n' : '';
      header += 'precision '+precision+' float;\n';
      if (gl2) {
        if (fragment) header += 'out vec4 fragmentColor;\n';
        body = body.replace(/\battribute\b/g,'in').replace(/\bvarying\b/g,fragment?'in':'out')
          .replace(/\bgl_FragColor\b/g,'fragmentColor');
      }
      const shader = gl.createShader(type);
      gl.shaderSource(shader, header+shared+body);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
      return shader;
    }
    function pass(vertex, fragment, data, attributes) {
      const program = gl.createProgram();
      for (const shader of [compile(gl.VERTEX_SHADER,vertex),compile(gl.FRAGMENT_SHADER,fragment)]) {
        gl.attachShader(program,shader);
        gl.deleteShader(shader);
      }
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
      const uniform = {};
      for (const key of ['View','Look','Axis','Near','Far','Time','Travel','Warp','Fire','Hush','Level']) {
        uniform[key] = gl.getUniformLocation(program,'u'+key);
      }
      const buffer = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
      gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);
      const stride = Object.values(attributes).reduce((a,b)=>a+b,0);
      const attrs = Object.entries(attributes).map(([name,size]) => [gl.getAttribLocation(program,name),size]);
      return () => {
        gl.useProgram(program);
        gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
        let offset = 0;
        for (const [location,size] of attrs) {
          gl.enableVertexAttribArray(location);
          gl.vertexAttribPointer(location,size,gl.FLOAT,false,stride*4,offset*4);
          offset += size;
        }
        gl.uniform2f(uniform.View,canvas.width,canvas.height);
        gl.uniform2f(uniform.Look,camera.x,camera.y);
        gl.uniform2fv(uniform.Axis,axis);
        gl.uniform3fv(uniform.Near,near);
        gl.uniform3fv(uniform.Far,far);
        gl.uniform1f(uniform.Time,time);
        gl.uniform1f(uniform.Travel,travel);
        gl.uniform1f(uniform.Warp,Math.max(0,warp));
        gl.uniform1f(uniform.Fire,fire);
        gl.uniform1f(uniform.Hush,hush);
        gl.uniform1f(uniform.Level,level);
        gl.drawArrays(gl.TRIANGLES,0,data.length/stride);
        for (const [location] of attrs) gl.disableVertexAttribArray(location);
      };
    }
    const drawVeil = pass(screen,veil,new Float32Array([-1,-1,3,-1,-1,3]),{aPosition:2});
    // Immutable billboard geometry also works on WebGL1 without instancing.
    const starCount = 2400;
    const data = new Float32Array(starCount*6*6);
    const corners = [[-1,-1],[1,-1],[-1,1],[1,-1],[1,1],[-1,1]];
    for (let i=0;i<starCount;i++) {
      const seed = [(Math.random()-.5)*16,(Math.random()-.5)*16,Math.random(),Math.random()];
      corners.forEach((point,j) => data.set([...seed,...point],36*i+6*j));
    }
    const drawStars = pass(project,stars,data,{aSeed:4,aCorner:2});
    gl.disable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE,gl.ONE);
    const rgb = hex => [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255);
    const near = rgb('#4678ff'), far = rgb('#a686ff');
    let palette = [...near,...far], level = .75, brightness = .75;
    let bend = 0, warp = 0, time = 0, travel = 0, fire = 0, hush = 0;
    let axis = [1,0], launch = false, epilogue = false;
    let budget = 1150000, frames = 0, elapsed = 0;
    function resize() {
      const ratio = Math.min(devicePixelRatio || 1,1.8,Math.sqrt(budget/(innerWidth*innerHeight)));
      const width = Math.max(1,Math.round(innerWidth*ratio)), height = Math.max(1,Math.round(innerHeight*ratio));
      if (width !== canvas.width || height !== canvas.height) {
        canvas.width = width;
        canvas.height = height;
        gl.viewport(0,0,width,height);
      }
    }
    resize();
    canvas.dataset.renderer = gl2 ? 'webgl2' : 'webgl';
    return {
      resize,
      focus(slide) {
        const moods = {
          blue:['#2868fc','#a89aff'],
          opening:['#5c48df','#ec90ff'], numbers:['#1089aa','#67ffc3'], apps:['#2868fc','#a89aff'],
          families:['#36428c','#f08a5d'], spend:['#0c7054','#6ee7b7'],
          orchestration:['#6c1d6e','#ff8cc6'], clock:['#7551e1','#d68cff'], heatmap:['#0d968e','#8ef6cd'],
          words:['#ba1760','#ff90b5'], mixtape:['#b83c18','#ff9d6e'], 'before-active':['#284694','#ffe48f'],
          'share-card':['#2668f6','#ffd672'],
        };
        const tones = moods[slide.id] || (slide.classList.contains('month') ?
          [slide.style.getPropertyValue('--base'),slide.style.getPropertyValue('--accent')] : moods.blue);
        palette = tones.flatMap(rgb);
        launch = false;
        epilogue = false;
        brightness = .96;
        canvas.dataset.mood = slide.id;
      },
      surge(direction, sign, style) {
        axis = direction === 'y' ? [0,sign] : [sign,0];
        const thrust = style === 'warp-zoom' ? 49 : style === 'deck-3d' ? 24 : 33;
        bend = Math.min(56,bend+thrust);
        canvas.dataset.axis = direction;
      },
      draw(dt) {
        // Integrate the damped spring in bounded substeps, including at 30 Hz.
        for (let left=dt;left>0;left-=1/120) {
          const step = Math.min(left,1/120);
          bend -= (24*bend+138*warp)*step;
          warp += bend*step;
        }
        time += dt;
        travel = (travel+dt*(.125+warp*10.5)) % (1/.118);
        const damp = 1-Math.exp(-dt*5.3);
        for (let i=0;i<3;i++) {
          near[i] += (palette[i]-near[i])*damp;
          far[i] += (palette[i+3]-far[i])*damp;
        }
        level += (brightness-level)*damp;
        fire += (Number(launch)-fire)*damp;
        hush += (Number(epilogue)-hush)*damp;
        gl.clear(gl.COLOR_BUFFER_BIT);
        drawVeil();
        drawStars();
        // Fit sustained fill rate on integrated GPUs. Never throttle input or
        // drive animation by a frame counter on a high-refresh display.
        frames++;
        elapsed += dt;
        if (frames >= 80) {
          if (elapsed/frames > .023 && budget > 360000) {
            budget = Math.max(360000,budget*.72);
            resize();
          }
          frames = elapsed = 0;
        }
      }
    };
  }

  const camera = {x:0,y:0,tx:0,ty:0};
  let lastTick = 0, raf = 0, tilted, surface, noGPU = false;
  function clearTilt() {
    if (surface) {
      for (const name of ['--rx','--ry','--gleam','--shine']) surface.style.removeProperty(name);
    }
    tilted = surface = null;
  }
  function lookAt(slide) {
    if (tilted === slide) return;
    clearTilt();
    tilted = slide;
    surface = slide?.querySelector('.flip-scene,.emblem,.content > .seasons,.collector-card,.reader-page .paper');
  }
  function motionTick(now) {
    raf = 0;
    const dt = lastTick ? Math.max(.001,Math.min(.045,(now-lastTick)/1000)) : 1/60;
    lastTick = now;
    const factor = 1-Math.exp(-10*dt);
    const moving = Math.abs(camera.x-camera.tx)+Math.abs(camera.y-camera.ty) > .0003;
    if (moving) {
      camera.x += (camera.tx-camera.x)*factor;
      camera.y += (camera.ty-camera.y)*factor;
      if (surface && tilted?.classList.contains('onstage')) {
        const tilt = tilted.classList.contains('reader-page') ? .9 : tilted.id === 'apps' ? 10 : 4.2;
        surface.style.setProperty('--rx',(-camera.y*tilt).toFixed(2)+'deg');
        surface.style.setProperty('--ry',(camera.x*tilt).toFixed(2)+'deg');
        surface.style.setProperty('--gleam',(camera.x*57).toFixed(2)+'%');
        surface.style.setProperty('--shine',Math.min(.82,Math.hypot(camera.x,camera.y)).toFixed(3));
      }
    }
    if (stage.classList.contains('live')) flight.draw(dt);
    if (moving || stage.classList.contains('live')) raf = requestAnimationFrame(motionTick);
  }
  function startTick() {
    if (!raf && !document.hidden && !reduced.matches && !isOpen(theater)) raf = requestAnimationFrame(motionTick);
  }
  function syncStage(inTransit = false) {
    const enabled = !reduced.matches && !document.hidden && !isOpen(theater) && (story || active.size > 0);
    // The reading surface keeps its original contrast, even in a two-column panorama.
    const print = story ? slides[index].matches('.reader-page,.news-stage')
      : Array.from(active.keys()).some(s=>s.matches('.reader-page,.news-stage'));
    const project = enabled && (!print || inTransit);
    stage.classList.toggle('print-edge',print && inTransit);
    if (project && !flight && !noGPU) {
      try { flight = createFlight(stage); }
      catch (err) { stage.dataset.error = err.message; }
      noGPU = !flight;
    }
    const live = project && !!flight;
    stage.classList.toggle('live',live);
    if (live) {
      flight.focus(slides[index]);
      startTick();
    } else {
      cancelAnimationFrame(raf);
      lastTick = raf = 0;
    }
    if (!enabled) {
      clearTilt();
      camera.x = camera.y = camera.tx = camera.ty = 0;
    }
  }
  stage.addEventListener('webglcontextlost', e => {
    e.preventDefault();
    noGPU = true;
    flight = null;
    syncStage();
  });
  stage.addEventListener('webglcontextrestored', () => { noGPU = false; syncStage(); });
  main.addEventListener('pointermove', e => {
    if (reduced.matches || isOpen(theater) || !e.isPrimary) return;
    const slide = story ? slides[index] : e.target.closest('.slide');
    if (!slide) return;
    if (e.target.closest('button:not(.flip-card)')) return resetLook();
    lookAt(slide);
    camera.tx = Math.min(1,Math.max(-1,e.clientX/innerWidth*2-1));
    camera.ty = Math.min(1,Math.max(-1,e.clientY/innerHeight*2-1));
    startTick();
  }, {passive:true});
  function resetLook() { camera.tx = camera.ty = 0; startTick(); }
  main.addEventListener('pointerleave',resetLook);
  main.addEventListener('pointerup',e=>{ if (e.pointerType !== 'mouse') resetLook(); });

  // Share the intro's two Blob URLs with the cover and the Apps turntable.
  let cinemaPayloads = null;
  const cinemaUrls = new Map();
  function getLoopUrl(key) {
    if (cinemaUrls.has(key)) return cinemaUrls.get(key);
    if (cinemaPayloads === null) {
      const node = $('#cinema-3d');
      try { cinemaPayloads = node ? JSON.parse(node.textContent || '{}') : {}; }
      catch { cinemaPayloads = {}; }
      node?.remove();
    }
    const b64 = cinemaPayloads[key];
    if (!b64) return '';
    try {
      const bin = atob(b64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const url = URL.createObjectURL(new Blob([bytes], {type: 'video/mp4'}));
      delete cinemaPayloads[key];
      cinemaUrls.set(key, url);
      return url;
    } catch {
      return '';
    }
  }
  function videoVisible(v) {
    return !document.hidden && !reduced.matches && !!v.closest('.onstage,dialog[open]') &&
      !v.closest('dialog.ready .recording');
  }
  function syncVideos(container, shouldPlay) {
    if (!container) return;
    if (!shouldPlay) {
      for (const pv of container.querySelectorAll('video.pack-video')) {
        if (!pv.paused) pv.pause();
      }
    }
    for (const v of container.querySelectorAll('video.cinema-bg')) {
      if (shouldPlay && videoVisible(v)) {
        v.muted = true;
        v.loop = true;
        v.playsInline = true;
        if (!v.dataset.bound) {
          v.dataset.bound = '1';
          v.addEventListener('playing', () => {
            if (!videoVisible(v)) {
              v.pause();
              return;
            }
            v.classList.add('is-playing');
            v.parentElement?.classList.add('has-video');
          });
          v.addEventListener('canplay', () => {
            if (v.paused && videoVisible(v)) {
              v.play().catch(() => {});
            }
          });
          v.addEventListener('error', () => {
            v.classList.remove('is-playing');
            v.parentElement?.classList.remove('has-video');
          });
        }
        if (!v.src) {
          const url = getLoopUrl(v.dataset.loop);
          if (!url) continue;
          v.preload = 'auto';
          v.src = url;
        }
        v.play().catch(() => {});
      } else if (!v.paused) {
        v.pause();
      }
    }
  }

  function reveal(slide) {
    if (slide.classList.contains('onstage')) return;
    slide.classList.add('onstage','seen');
    syncVideos(slide,true);
    if (slide.id === 'share-card') fitCardSlots();
    paintSlideCanvases(slide, reduced.matches);
    if (!reduced.matches) {
      slide.classList.add('entering');
      countUp(slide);
    }
  }
  function pause(slide) {
    slide.classList.remove('onstage','entering');
    if (slide.id === 'families') resetFamiliesTransient();
    if (slide.id === 'mixtape') resetMixtapeTransient();
    if (slide.id === 'share-card' && slide.dataset.pack === 'opening') finishUnseal(slide, true);
    syncVideos(slide,false);
    settleNumbers(slide);
  }
  function highlightMonth() {
    for (const b of monthLinks) {
      if (b.dataset.to === slides[index].id.replace(/^news-/, 'month-')) b.setAttribute('aria-current','true');
      else b.removeAttribute('aria-current');
    }
  }
  function observe() {
    if (!('IntersectionObserver' in window)) {
      fitText(slides);
      slides.forEach(reveal);
      return;
    }
    preflight = new IntersectionObserver(entries => {
      for (const e of entries) {
        if (e.isIntersecting) nearby.add(e.target);
        else nearby.delete(e.target);
      }
      if (!story && !isOpen(theater)) fitText(entries.filter(e => e.isIntersecting).map(e => e.target));
    }, {rootMargin:'220px 0px'});
    observer = new IntersectionObserver(entries => {
      if (story || isOpen(theater)) return;
      for (const entry of entries) {
        const slide = entry.target;
        if (entry.isIntersecting) {
          active.set(slide, entry.intersectionRatio);
          reveal(slide);
        } else {
          active.delete(slide);
          pause(slide);
        }
      }
      // Preserve an in-flight smooth jump so clicking #story mid-scroll lands on the chosen slide.
      if (pendingJump.target >= 0) {
        if ((active.get(slides[pendingJump.target]) || 0) > 0.35) {
          index = preferred = pendingJump.target;
          pendingJump.target = -1;
          highlightMonth();
          syncStage();
          return;
        }
        if (performance.now() < pendingJump.until) {
          index = pendingJump.target;
          highlightMonth();
          syncStage();
          return;
        }
        pendingJump.target = -1;
      }
      // Preserve the chosen month when two pages share a row on a wide screen.
      let best = active.get(slides[index]) || 0;
      for (const [slide, score] of active) {
        if (score > best + .01) {
          index = slides.indexOf(slide);
          best = score;
        }
      }
      const chosen = active.get(slides[preferred]);
      if (chosen > 0 && chosen >= best - .01) {
        index = preferred;
      }
      highlightMonth();
      syncStage();
    }, {rootMargin: '-'+$('nav').offsetHeight+'px 0px 0px', threshold: [0,.1,.25,.4,.5,.6,.75,.9,1]});
    slides.forEach(slide => {
      preflight.observe(slide);
      observer.observe(slide);
    });
  }
  let drag = null, dragFrame = 0, snapMotion, wheelGesture;
  let pendingJump = {target: -1, until: 0};
  const pager = $('.pager');
  let learned = false;
  function learnedSwipe() {
    learned = true;
    pager.classList.remove('hint');
  }
  function resetMotion() {
    if (drag) clearDrag();
    resetDragAnimations();
  }
  function setPager() {
    $('#previous').disabled = index === 0;
    $('#next').disabled = index === slides.length - 1;
    const position = String(index+1).padStart(2,'0')+' / '+String(slides.length).padStart(2,'0');
    const chapter = slides[index];
    const beat = chapter.matches('.news-stage') ? '　'+chapter.dataset.beat+'/2' : '';
    $('.location').textContent = position+'　'+chapter.getAttribute('aria-label')+beat;
    $('.progress i').style.transform = 'scaleX(' + (index+1)/slides.length + ')';
    pager.classList.toggle('hint',!learned && index === 0 && !reduced.matches);
  }
  // A drag and its release use the same 3D path. Starting the snap at the
  // last finger displacement avoids a jump on either axis.
  function pose(axis, displacement, arriving = false) {
    const d = Math.abs(displacement);
    const along = (displacement*100).toFixed(3)+'%';
    const tilt = (displacement*(arriving?13:17)).toFixed(3);
    const x = axis === 'x' ? along : '0', y = axis === 'y' ? along : '0';
    return 'translate3d('+x+','+y+','+(-d*185)+'px) rotateX('+
      (axis==='y'?-tilt:0)+'deg) rotateY('+(axis==='x'?tilt:0)+'deg) scale('+(1-.105*d)+')';
  }
  // Only the current story owns animations. Synchronous cancellation also
  // clears a departing second story when another gesture wins the race.
  const beatMotions = new Set();
  function animateBeat(el, id, frames, duration, delay = 0, easing = spring) {
    const a = el.animate(frames,{duration,delay,easing,fill:'backwards'});
    a.id = id;
    beatMotions.add(a);
    a.onfinish = () => beatMotions.delete(a);
    return a;
  }
  function clearBeatMotion() {
    for (const motion of beatMotions) motion.cancel();
    beatMotions.clear();
    for (const seal of main.querySelectorAll('.punch')) seal.classList.remove('punch');
    for (const el of main.querySelectorAll('.inserting,.departing')) {
      el.classList.remove('inserting','departing');
      el.style.removeProperty('--peek');
      el.style.removeProperty('--sheet-height');
    }
  }
  function burst(slide, number, progress = 0) {
    if (reduced.matches || !story || !slide.matches('.news-stage')) return;
    const event = slide.querySelector('[data-event="'+number+'"]');
    const seal = event.querySelector('.event-seal');
    const first = number === 1;
    seal.classList.add('punch');
    // Put the logo in the optical center, then resolve it into the byline.
    const centerX = event.clientWidth/2-seal.offsetLeft-seal.offsetWidth/2;
    const centerY = event.clientHeight/2-seal.offsetTop-seal.offsetHeight/2;
    const size = first ? 2.08 : 2.5;
    const at = (x,y,s) => 'translate3d('+x+'px,'+y+'px,0) scale('+s+')';
    const delay = first ? 70 : 0;
    animateBeat(seal, 'logo-punch', [
      {transform:at(490*(1-progress)+centerX,centerY,.74), opacity:progress, easing:'cubic-bezier(.17,.67,.22,1)'},
      {transform:at(centerX-7,centerY,size*1.08), opacity:1, offset:.33, easing:spring},
      {transform:at(centerX,centerY,size), opacity:1, offset:.48, easing:'cubic-bezier(.55,.04,.1,1)'},
      {transform:'none', opacity:1}
    ], first ? 960 : 760,delay,'linear');
    animateBeat(event.querySelector('.event-surface'),'sheet-unfold',[
      {transform:'scale(.09)', opacity:progress},
      {transform:'scale(1.015)', opacity:1, offset:.79},
      {transform:'none', opacity:1}
    ],first ? 550 : 465,delay+(first ? 410 : 275));
    for (const part of event.querySelectorAll('.event-line,.event-copy')) {
      animateBeat(part,'headline-in',[
        {opacity:0,transform:'translate3d(44px,0,0)'},
        {opacity:1,transform:'none'}
      ],450,delay+(first ? 580 : 430)+(part.matches('.event-copy') ? 65 : 0));
    }
  }
  function canStepWithin() { return false; }
  function prepareStage(slide) {
    if (story && slide.matches('.reader-page[data-has-dispatch]')) swapEdition(slide);
  }
  // The same sheet can leave on a backward turn or spring back after a
  // cancelled preview. Keep its measured height while it is out of flow.
  function dismissSheet(lower, height, start, cancelled = false) {
    lower.style.setProperty('--sheet-height',height+'px');
    lower.classList.add('departing');
    const departure = animateBeat(lower,'remove-story',[
      {transform:'translate3d('+start+'%,0,0)',opacity:1},
      {transform:'translate3d(110%,0,0)',opacity:0}
    ],cancelled ? 310 : 340,0,cancelled ? spring : 'ease-in');
    departure.addEventListener('finish',()=>{
      lower.classList.remove('departing');
      lower.style.removeProperty('--sheet-height');
    });
  }
  function changeBeat(slide, direction, offset) {
    resetMotion();
    const top = slide.querySelector('.event');
    const lower = slide.querySelector('[data-event="2"]');
    const parts = Array.from(top.querySelectorAll('.event-surface,.event-seal,.event-line,.event-copy'));
    const rects = parts.map(el => el.getBoundingClientRect());
    const height = lower.offsetHeight;
    slide.dataset.beat = direction>0 ? '2' : '1';
    fitted.delete(slide);
    fitText([slide]);
    setPager();
    if (reduced.matches) return true;
    // FLIP the first sheet from its actual size at this viewport and zoom.
    const zoom = top.getBoundingClientRect().width/top.offsetWidth;
    const ends = parts.map(el => el.getBoundingClientRect());
    parts.forEach((el,i)=>{
      const first = rects[i], end = ends[i];
      if (!end.width || !end.height) return;
      const x = (first.left-end.left+(first.width-end.width)/2)/zoom;
      const y = (first.top-end.top+(first.height-end.height)/2)/zoom;
      const scale = el.matches('.event-surface,.event-seal')
        ? 'scale('+(first.width/end.width)+','+(first.height/end.height)+')' : 'scale(1.05)';
      animateBeat(el,'headline-reflow',[
        {transform:'translate3d('+x+'px,'+y+'px,0) '+scale}, {transform:'none'}
      ],515);
    });
    const progress = Math.abs(offset);
    if (direction>0) {
      animateBeat(lower,'insert-story',[
        {transform:'translate3d('+(1-progress)*100+'%,0,0) rotateY('+(progress ? 0 : -12)+'deg)'},
        {transform:'none'}
      ],530);
      burst(slide,2,progress);
    } else {
      dismissSheet(lower,height,progress*100);
    }
    return true;
  }
  let stopSwatGame = () => {};
  function step(direction, axis, offset = 0) {
    stopSwatGame();
    return turn(index+direction,axis,offset);
  }
  function clearOverlay() {}

  function choreograph(previous, current, inputAxis, sign, offset) {
    const style = (sign<0 ? previous : current).dataset.transition || 'push-left';
    const progress = Math.abs(offset);
    const axis = style === 'push-left' ? 'x' : inputAxis;
    const duration = Math.max(460, Math.round((style === 'warp-zoom' ? 620 : 580) - progress * 150));
    main.dataset.turn = style;
    previous.classList.add('leaving');
    if (stage.classList.contains('live')) flight.surge(axis,sign,style);
    const along = (pct,z=0) => 'translate3d('+(axis==='x'?pct+'%':'0')+','+
      (axis==='y'?pct+'%':'0')+','+z+'px)';
    const last = {transform:'none',opacity:1};
    const dragFrom = {transform:pose(inputAxis,offset),opacity:1-.32*progress};
    const dragTo = {transform:pose(inputAxis,sign+offset,true),opacity:Math.min(1,.45+progress)};
    let enter, leave;
    if (style === 'warp-zoom') {
      leave = [dragFrom,{transform:along(-sign*(4+progress*100),sign*160)+' scale('+(sign>0?1.12:.88)+')',opacity:0,offset:.68},{transform:'scale(1.12)',opacity:0}];
      enter = [offset ? dragTo : {transform:along(sign*6,-sign*260)+' scale('+(sign>0?.88:1.12)+')',opacity:.08},last];
    } else {
      leave = [dragFrom,{transform:along(-sign*104,-72)+' scale(.96)',opacity:.7}];
      enter = [offset ? dragTo : {transform:along(sign*100,-48)+' scale(.98)',opacity:.94},last];
    }
    const outgoing = exitMotion = previous.animate(leave,{duration,easing:spring});
    const incoming = enterMotion = current.animate(enter,{duration,easing:spring});
    outgoing.id = style+'-exit';
    incoming.id = style+'-enter';
    outgoing.onfinish = () => {
      if (exitMotion === outgoing) previous.classList.remove('leaving');
    };
    incoming.onfinish = () => {
      if (enterMotion !== incoming) return;
      delete main.dataset.turn;
      if (current.matches('.reader-page')) syncStage();
    };
  }

  function turn(next, axis = 'x', offset = 0) {
    if (next < 0 || next >= slides.length || next === index || !story) return false;
    resetMotion();
    const previous = slides[index], current = slides[next], sign = Math.sign(next-index);
    index = next;
    if (previous.contains(document.activeElement)) document.activeElement.blur();
    pause(previous);
    previous.classList.remove('current');
    previous.inert = true;
    current.classList.add('current');
    current.inert = false;
    prepareStage(current,sign);
    fitText([current]);
    reveal(current);
    clearTilt();
    syncStage(true);
    if (!reduced.matches) choreograph(previous,current,axis,sign,offset);
    setPager();
    return true;
  }
  function moveTo(n, smooth) {
    if (n < 0 || n >= slides.length) return;
    if (story) return turn(n);
    preferred = index = n;
    if (smooth && !reduced.matches) {
      pendingJump = {target: n, until: performance.now() + 1400};
    } else {
      pendingJump.target = -1;
    }
    slides[n].scrollIntoView({behavior: smooth && !reduced.matches ? 'smooth' : 'auto', block: 'start'});
    highlightMonth();
  }
  function mode(isStory, n = index) {
    stopSwatGame();
    cancelAnimationFrame(resizeFrame);
    observer?.disconnect();
    preflight?.disconnect();
    active.clear();
    nearby.clear();
    resetMotion();
    wheelGesture = null;
    pendingJump.target = -1;
    story = isStory;
    index = n;
    root.classList.toggle('story-mode', story);
    root.classList.toggle('scroll-mode', !story);
    root.classList.remove('intro-pending');
    $('#story').setAttribute('aria-pressed',String(story));
    $('#scroll').setAttribute('aria-pressed',String(!story));
    if (story && document.activeElement instanceof HTMLElement) document.activeElement.blur();
    slides.forEach((slide,i) => {
      slide.classList.toggle('current',story && n === i);
      slide.inert = story && n !== i;
      if (slide.id === 'share-card') {
        clearTimeout(packTimer);
        clearTimeout(unsealFadeTimer);
        slide.classList.remove('unsealing');
        setPackState(slide, (story && !reduced.matches && !packOpened) ? 'sealed' : 'opened');
        const st = slide.querySelector('.pack-stage');
        if (st) st.style.setProperty('--tear', '0');
      }
      prepareStage(slide,1);
      pause(slide);
    });
    sizeArt();
    if (story) {
      window.scrollTo(0,0);
      reveal(slides[n]);
      burst(slides[n],1);
      setPager();
    } else {
      moveTo(n,false);
      observe();
    }
    syncStage();
  }
  let windowDragBound = false;
  function bindWindowDrag(on) {
    if (on === windowDragBound) return;
    windowDragBound = on;
    const method = on ? 'addEventListener' : 'removeEventListener';
    window[method]('pointermove', moveDrag);
    window[method]('pointerup', onWindowPointerUp);
    window[method]('pointercancel', onWindowPointerCancel);
  }
  function onWindowPointerUp(e) { finishDrag(e); }
  function onWindowPointerCancel(e) { finishDrag(e, true); }
  function clearDrag() {
    if (!drag) return;
    cancelAnimationFrame(dragFrame);
    dragFrame = 0;
    const {slide,peek,pointer,within,swimming,captured} = drag;
    drag = null;
    bindWindowDrag(false);
    main.classList.remove('dragging');
    if (within) clearBeatMotion();
    if (swimming) clearOverlay();
    if (captured && main.hasPointerCapture && main.hasPointerCapture(pointer)) {
      try { main.releasePointerCapture(pointer); } catch {}
    }
    for (const el of [slide,peek]) {
      if (!el) continue;
      el.classList.remove('peeking');
      el.style.removeProperty('transform');
      el.style.removeProperty('opacity');
    }
  }
  function paintDrag() {
    dragFrame = 0;
    if (!drag || !drag.axis || reduced.matches) return;
    const {axis,slide,distance,size} = drag;
    const direction = -Math.sign(distance);
    const within = canStepWithin(slide,direction);
    const adjacent = direction && !within ? slides[index+direction] : null;
    if (drag.peek !== adjacent) {
      if (drag.peek) {
        drag.peek.classList.remove('peeking');
        drag.peek.style.removeProperty('transform');
        drag.peek.style.removeProperty('opacity');
      }
      drag.peek = adjacent;
      if (adjacent) {
        adjacent.classList.add('peeking');
        prepareStage(adjacent,direction);
        fitText([adjacent]);
      }
    }
    const fraction = distance/size;
    drag.within = false;
    drag.swimming = false;
    const amount = adjacent ? Math.min(.92,Math.abs(fraction)*.93) : .14*(1-Math.exp(-Math.abs(fraction)*3));
    drag.offset = Math.sign(distance)*amount;
    slide.style.transform = pose(axis,drag.offset);
    slide.style.opacity = 1-.32*amount;
    if (adjacent) {
      adjacent.style.transform = pose(axis,direction+drag.offset,true);
      adjacent.style.opacity = Math.min(1,.45+amount);
    }
  }
  function finishDrag(e, cancelled = false) {
    if (!drag || (e && e.pointerId !== drag.pointer)) return;
    if (!cancelled) moveDrag(e);
    if (!drag.axis) return clearDrag();
    const {axis,offset,velocity,distance,size,slide,lastTime,fromInteractive} = drag;
    if (fromInteractive) {
      suppressClick = true;
      clearTimeout(suppressTimer);
      suppressTimer = setTimeout(() => { suppressClick = false; }, 450);
    }
    const quick = Math.abs(distance) > 13 && Math.sign(velocity) === Math.sign(distance)
      && Math.abs(velocity) > .48 && e && e.timeStamp-lastTime < 100;
    const commit = !cancelled && (Math.abs(distance) > Math.min(110,size*.16) || quick);
    clearDrag();
    if (commit && step(-Math.sign(distance),axis,offset)) {
      learnedSwipe();
    } else if (!reduced.matches && offset) {
      snapMotion = slide.animate([{transform:pose(axis,offset)}, {transform:'none'}],{duration:380,easing:spring});
    }
  }
  let suppressClick = false, suppressTimer = 0;
  function moveDrag(e) {
    if (!drag || drag.pointer !== e.pointerId) return;
    const x = e.clientX-drag.x, y = e.clientY-drag.y;
    if (!drag.axis) {
      if (Math.hypot(x,y) < 6) return;
      resetDragAnimations();
      drag.axis = Math.abs(x) > Math.abs(y) ? 'x' : 'y';
      drag.size = drag.axis === 'x' ? main.clientWidth : main.clientHeight;
      if (!drag.captured) {
        try {
          main.setPointerCapture(drag.pointer);
          drag.captured = true;
        } catch {
          drag.captured = false;
          bindWindowDrag(true);
        }
      }
      main.classList.add('dragging');
    }
    const distance = drag.axis === 'x' ? x : y;
    if (distance !== drag.distance) {
      const dt = Math.max(6,e.timeStamp-drag.lastTime);
      drag.velocity = (distance-drag.distance)/dt;
      drag.distance = distance;
      drag.lastTime = e.timeStamp;
    }
    if (!dragFrame) dragFrame = requestAnimationFrame(paintDrag);
  }
  function resetDragAnimations() {
    clearBeatMotion();
    clearOverlay();
    delete main.dataset.turn;
    snapMotion?.cancel();
    enterMotion?.cancel();
    exitMotion?.cancel();
    enterMotion = exitMotion = null;
    document.querySelectorAll('.leaving').forEach(el=>el.classList.remove('leaving'));
    if (stage.classList.contains('print-edge')) syncStage();
  }
  main.addEventListener('click', e => {
    if (!suppressClick || e.detail === 0) return;
    suppressClick = false;
    clearTimeout(suppressTimer);
    e.preventDefault();
    e.stopPropagation();
  }, true);
  main.addEventListener('pointerdown',e=>{
    suppressClick = false;
    clearTimeout(suppressTimer);
    if (!story || modalOpen() || e.button !== 0) return;
    if (!e.isPrimary) { finishDrag(null,true); return; }
    const interactive = e.target.closest('button, a, input, textarea, select, [contenteditable], [role=button]');
    const touchPassThrough = interactive && (
      (e.pointerType === 'touch' && interactive.matches('.flip-card, .collector-card, .string')) ||
      interactive.matches('.fam-seg')
    );
    if (interactive && !touchPassThrough) return;
    clearDrag();
    drag = {pointer:e.pointerId,x:e.clientX,y:e.clientY,lastTime:e.timeStamp,
      slide:slides[index],distance:0,velocity:0,axis:'',offset:0,peek:null,
      fromInteractive:!!touchPassThrough,captured:false};
    bindWindowDrag(true);
  });
  // Ignore bubbled lostpointercapture from child controls (.flip-card/.string) when main acquires capture.
  main.addEventListener('lostpointercapture',e=>{
    if (e.target === main && drag && drag.captured && e.pointerId === drag.pointer) finishDrag(e,true);
  });
  addEventListener('blur',()=>finishDrag(null,true));

  // Latch one decision for an entire trackpad burst, including its decaying
  // inertial tail. Ignore ctrl+wheel (pinch zoom). Panorama scrolls natively.
  addEventListener('wheel',e=>{
    preferred = -1;
    pendingJump.target = -1;
    if (!story || modalOpen() || e.ctrlKey || e.metaKey || drag) return;
    if (e.cancelable) e.preventDefault();
    const scale = e.deltaMode === 1 ? 18 : e.deltaMode === 2 ? innerHeight : 1;
    const x = e.deltaX*scale, y = e.deltaY*scale;
    if (!x && !y) return;
    const now = e.timeStamp;
    const axis = Math.abs(x) > Math.abs(y) ? 'x' : 'y';
    const delta = axis === 'x' ? x : y;
    const prev = wheelGesture;
    const gap = prev ? now-prev.last : Infinity;
    const magnitude = Math.abs(delta);
    const changed = prev && (prev.axis !== axis || Math.sign(delta) !== Math.sign(prev.sum));
    // A new flick may interrupt a fading tail. Repeated equal or shrinking
    // pulses from a single swipe must stay latched, even on a slow GPU.
    const decaying = prev?.fired && !changed && magnitude <= prev.magnitude;
    const gapLimit = decaying && now-prev.firedAt < 590 ? 450 : 205;
    const reset = !prev || gap > gapLimit || (gap > 65 && magnitude >= 32 &&
      (changed || (prev.fired && magnitude > prev.magnitude*2.5)));
    if (reset) wheelGesture = {axis,last:now,sum:0,fired:false};
    const gesture = wheelGesture;
    gesture.last = now;
    gesture.magnitude = magnitude;
    if (gesture.fired) return;
    gesture.sum += gesture.axis === 'x' ? x : y;
    if (Math.abs(gesture.sum) < 32) return;
    gesture.fired = true;
    gesture.firedAt = now;
    if (step(Math.sign(gesture.sum),gesture.axis)) learnedSwipe();
  },{passive:false});

  const percent = $('#percent'), tape = $('.tape i');
  function finishRecording() {
    cancelAnimationFrame(introFrame);
    percentDisplay?.finish();
    percentDisplay = null;
    percent.firstElementChild.textContent = '100%';
    tape.style.transform = 'scaleX(1)';
  }
  function ready() {
    finishRecording();
    theater.classList.add('ready');
    syncVideos($('.recording'), false);
    $('.curtain').inert = false;
    theater.focus({preventScroll:true});
  }
  function playIntro() {
    observer?.disconnect();
    preflight?.disconnect();
    curtainMotion?.cancel();
    theater.classList.remove('closing');
    theater.inert = false;
    slides.forEach(pause);
    cancelAnimationFrame(introFrame);
    theater.classList.remove('ready');
    $('.curtain').inert = true;
    openDialog(theater);
    resetMotion();
    syncStage();
    syncVideos(theater, true);
    if (reduced.matches) return ready();
    percentDisplay = makeDisplay(percent, '100%');
    const start = performance.now();
    function record(now) {
      const t = Math.min(1, Math.max(0,(now-start)/1700));
      const progress = 1 - Math.pow(1-t,3);
      percentDisplay.draw(Math.floor(progress*100) + '%');
      tape.style.transform = 'scaleX(' + progress + ')';
      if (t < 1) introFrame = requestAnimationFrame(record);
      else ready();
    }
    record(start);
  }
  function dismiss(useStory, n) {
    finishRecording();
    syncVideos(theater, false);
    closeDialog(theater);
    if (theater.animate && !reduced.matches && theater.classList.contains('ready')) {
      // Release modal focus immediately. Only its non-interactive image dissolves.
      theater.inert = true;
      theater.classList.add('closing');
      curtainMotion = theater.animate([{opacity:1,transform:'none'}, {opacity:0,transform:'scale(1.04)'}],
        {duration:460,easing:spring});
      curtainMotion.onfinish = () => theater.classList.remove('closing');
    }
    mode(useStory,n);
    if (slides[n].animate && !reduced.matches) {
      slides[n].animate([{opacity:.42,transform:'translate3d(0,8px,0)'},{opacity:1,transform:'none'}],
        {duration:510,easing:spring});
    }
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
  }
  theater.addEventListener('close', () => root.classList.remove('intro-pending'));
  $('#skip').onclick = () => dismiss(story,index);
  $('#start').onclick = () => dismiss(true,0);
  theater.oncancel = event => { event.preventDefault(); dismiss(story,index); };
  $('#replay').onclick = playIntro;
  $('#previous').onclick = () => step(-1);
  $('#next').onclick = () => step(1);
  $('#story').onclick = () => {
    if (!story) {
      const targetIdx = pendingJump.target >= 0 ? pendingJump.target : index;
      pendingJump.target = -1;
      mode(true, targetIdx);
    }
  };
  $('#scroll').onclick = () => { if (story) mode(false); };
  if (flip) flip.onclick = $('.flip-toggle').onclick = () => showSide(flip.getAttribute('aria-pressed') !== 'true');
  document.querySelectorAll('[data-to]').forEach(button => {
    button.onclick = () => {
      const to = slides.findIndex(s => s.id === button.dataset.to);
      if (isOpen(theater)) dismiss(true,to);
      else moveTo(to,true);
    };
  });
  document.querySelectorAll('[data-theme]').forEach(b => b.onclick = () => {
    pickTheme(b.dataset.theme);
  });
  function readEdition(slide) {
    resetMotion();
    clearTilt();
    pause(slide);
    swapEdition(slide);
    fitText([slide]);
    reveal(slide);
    syncStage();
    slide.querySelector('.issue-toggle').focus({preventScroll:true});
    if (story) setPager();
    if (!reduced.matches) animateBeat(slide.querySelector('article'),'read-edition',
      [{opacity:.45,transform:'perspective(1200px) rotateX(-12deg) translateZ(-45px)'},{opacity:1,transform:'none'}],
      450);
  }
  // Interactive 4090 Blender booster-pack tear-open & SSR reveal choreography.
  const shareCardSlide = $('#share-card');
  let packOpened = false, packTimer = 0, unsealFadeTimer = 0;
  function setPackState(slide, state) {
    slide.dataset.pack = state;
    const article = slide.querySelector('article');
    article.toggleAttribute('inert', state !== 'opened');
  }
  function finishUnseal(slide, immediate = false) {
    if (!slide) return;
    clearTimeout(packTimer);
    packTimer = 0;
    const vid = slide.querySelector('video.pack-video');
    if (vid) {
      if (!vid.paused) vid.pause();
      vid.classList.remove('is-playing');
    }
    slide.querySelector('.pack-sealed')?.classList.remove('has-video');
    packOpened = true;
    setPackState(slide, 'opened');
    const st = slide.querySelector('.pack-stage');
    if (st) st.style.setProperty('--tear', '0');
    fitted.delete(slide);
    fitText([slide]);
    fitCardSlots();
    if (!immediate && !reduced.matches) {
      slide.classList.add('unsealing', 'entering');
      clearTimeout(unsealFadeTimer);
      unsealFadeTimer = setTimeout(() => slide.classList.remove('unsealing'), 440);
      countUp(slide);
    } else {
      slide.classList.remove('unsealing');
    }
  }
  function openPack(slide, fromDrag = false) {
    if (!slide || slide.dataset.pack === 'opening') return;
    if (reduced.matches) return finishUnseal(slide, true);
    clearTimeout(packTimer);
    clearTimeout(unsealFadeTimer);
    slide.classList.remove('unsealing', 'entering');
    settleNumbers(slide);
    setPackState(slide, 'opening');
    const st = slide.querySelector('.pack-stage');
    if (st) {
      st.classList.remove('gripped');
      st.style.setProperty('--tear', fromDrag ? '1' : '0');
    }
    const vid = slide.querySelector('video.pack-video');
    const sealed = slide.querySelector('.pack-sealed');
    if (!vid) {
      packTimer = setTimeout(() => finishUnseal(slide), 340);
      return;
    }
    const url = vid.src || getLoopUrl(vid.dataset.packVideo);
    if (!url) {
      packTimer = setTimeout(() => finishUnseal(slide), 340);
      return;
    }
    // When the user dragged the seal manually, jump past the initial laser-zip (0.24s)
    // right into the foil strip tearing open so there is zero double-tear stutter!
    const startAt = fromDrag ? 0.24 : 0;
    vid.muted = true;
    vid.loop = false;
    vid.playsInline = true;
    if (!vid.dataset.packBound) {
      vid.dataset.packBound = '1';
      const showVideo = () => {
        if (slide.dataset.pack !== 'opening') { vid.pause(); return; }
        if (vid.classList.contains('is-playing')) return;
        vid.classList.add('is-playing');
        sealed?.classList.add('has-video');
        // The startup watchdog must not consume the 1.90s playback budget.
        clearTimeout(packTimer);
        packTimer = setTimeout(() => finishUnseal(slide), 2600);
      };
      vid.addEventListener('playing', showVideo);
      vid.addEventListener('timeupdate', () => {
        if (!vid.paused && vid.currentTime > 0) showVideo();
      });
      vid.addEventListener('ended', () => {
        if (slide.dataset.pack === 'opening') finishUnseal(slide);
      });
      vid.addEventListener('error', () => {
        if (slide.dataset.pack === 'opening') finishUnseal(slide);
      });
    }
    const seekAndPlay = () => {
      try { vid.currentTime = startAt; } catch {}
      const p = vid.play();
      if (p && p.catch) {
        p.catch(() => {
          if (slide.dataset.pack === 'opening') finishUnseal(slide);
        });
      }
    };
    packTimer = setTimeout(() => finishUnseal(slide), 4000);
    if (!vid.src) {
      vid.preload = 'auto';
      vid.src = url;
      if (startAt > 0) {
        vid.addEventListener('loadedmetadata', () => {
          if (slide.dataset.pack === 'opening') seekAndPlay();
        }, {once: true});
      } else {
        seekAndPlay();
      }
    } else {
      seekAndPlay();
    }
  }
  function resealPack(slide) {
    if (!slide || reduced.matches) return;
    clearTimeout(packTimer);
    clearTimeout(unsealFadeTimer);
    settleNumbers(slide);
    const vid = slide.querySelector('video.pack-video');
    if (vid) {
      if (!vid.paused) vid.pause();
      vid.classList.remove('is-playing');
    }
    slide.querySelector('.pack-sealed')?.classList.remove('has-video');
    slide.classList.remove('unsealing', 'entering');
    packOpened = false;
    setCollectorFlipped(false);
    setPackState(slide, 'sealed');
    const st = slide.querySelector('.pack-stage');
    if (st) {
      st.classList.remove('gripped');
      st.style.setProperty('--tear', '0');
    }
  }
  if (shareCardSlide) {
    const trigger = shareCardSlide.querySelector('.pack-tear-trigger');
    const stageEl = shareCardSlide.querySelector('.pack-stage');
    let tearDrag = null;
    trigger?.addEventListener('pointerdown', e => {
      if (e.button !== 0 || shareCardSlide.dataset.pack !== 'sealed') return;
      e.stopPropagation();
      tearDrag = {id: e.pointerId, x0: e.clientX, y0: e.clientY, moved: false, ratio: 0, axis: ''};
      try { trigger.setPointerCapture(e.pointerId); } catch {}
    });
    trigger?.addEventListener('pointermove', e => {
      if (!tearDrag || e.pointerId !== tearDrag.id) return;
      const dx = e.clientX - tearDrag.x0;
      const dy = Math.abs(e.clientY - tearDrag.y0);
      if (Math.hypot(dx, dy) >= 10) tearDrag.moved = true;
      if (!tearDrag.axis && tearDrag.moved) {
        if (dx > 12 && dx > dy * 1.4) {
          tearDrag.axis = 'tear';
          stageEl?.classList.add('gripped');
        } else if (dy >= 12 || dx < -12) {
          tearDrag.axis = 'page';
        }
      }
      if (tearDrag.axis !== 'tear') return;
      const w = Math.max(120, (stageEl?.clientWidth || 320) * 0.52);
      const ratio = Math.max(0, Math.min(1, dx / w));
      tearDrag.ratio = ratio;
      stageEl?.style.setProperty('--tear', ratio.toFixed(3));
      if (ratio >= 0.58) {
        const pid = tearDrag.id;
        tearDrag = null;
        try { trigger.releasePointerCapture(pid); } catch {}
        openPack(shareCardSlide, true);
      }
    });
    const endTear = (e, cancelled = false) => {
      if (!tearDrag || e.pointerId !== tearDrag.id) return;
      const {ratio, moved, x0, y0, axis} = tearDrag;
      tearDrag = null;
      stageEl?.classList.remove('gripped');
      const dx = e.clientX - x0, dy = e.clientY - y0;
      if (!cancelled && axis === 'tear' && ratio >= 0.34) {
        openPack(shareCardSlide, true);
      } else if (!cancelled && !moved && Math.hypot(dx, dy) < 10) {
        openPack(shareCardSlide, false);
      } else {
        stageEl?.style.setProperty('--tear', '0');
        if (!cancelled && story && Math.hypot(dx, dy) >= 48) {
          if (axis !== 'tear' && Math.abs(dy) > Math.abs(dx)) step(dy < 0 ? 1 : -1, 'y');
          else if (dx < -48) step(1, 'x');
        }
      }
    };
    trigger?.addEventListener('pointerup', e => endTear(e, false));
    trigger?.addEventListener('pointercancel', e => endTear(e, true));
    trigger?.addEventListener('click', e => {
      if (e.detail === 0 && shareCardSlide.dataset.pack === 'sealed') openPack(shareCardSlide);
    });
    shareCardSlide.querySelector('.repack-btn')?.addEventListener('click', () => {
      resealPack(shareCardSlide);
    });
    const collectorCardEl = shareCardSlide.querySelector('.collector-card.card-plate-mode');
    const flipCardBtn = shareCardSlide.querySelector('[data-card-flip]');
    const toggleCollectorFlip = () => {
      if (!collectorCardEl || shareCardSlide.dataset.pack !== 'opened') return;
      setCollectorFlipped(collectorCardEl.dataset.flipped !== 'true');
      fitCardSlots();
    };
    flipCardBtn?.addEventListener('click', toggleCollectorFlip);
    collectorCardEl?.addEventListener('click', toggleCollectorFlip);
    collectorCardEl?.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        toggleCollectorFlip();
      }
    });
    fitCardSlots();
    addEventListener('resize', fitCardSlots);
    document.fonts?.ready?.then(fitCardSlots);

    // Pure offline 1080x1440 Canvas 2D renderer for Download & Share buttons
    // (zero external deps, CSP-safe, reads live ZH/EN DOM, handles Safari SVG-taint fallback).
    const readVisibleText = el => {
      if (!el) return '';
      const lang = root.dataset.language === 'en' ? 'en' : 'zh';
      const clone = el.cloneNode(true);
      clone.querySelectorAll('.digit-tray, [aria-hidden="true"]').forEach(n => n.remove());
      clone.querySelectorAll('[data-edition]').forEach(n => {
        if (n.dataset.edition !== lang) n.remove();
      });
      return clone.textContent.replace(/\s+/g, ' ').trim();
    };
    const extractBgUrl = (el, pseudo = null) => {
      if (!el) return '';
      const bg = getComputedStyle(el, pseudo).backgroundImage || '';
      const m = bg.match(/url\((["']?)(data:[^"')]+)\1\)/);
      return m ? m[2] : '';
    };
    const loadImg = src => new Promise(res => {
      if (!src) return res(null);
      const im = new Image();
      im.onload = () => res(im);
      im.onerror = () => res(null);
      im.src = src;
    });
    const brandIconDataUrl = (brandId, color = '#f2f7ff') => {
      const sym = document.getElementById('brand-' + brandId);
      if (!sym) return '';
      const vb = sym.getAttribute('viewBox') || '0 0 24 24';
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb}" fill="${color}" color="${color}" style="color:${color}">${sym.innerHTML}</svg>`;
      try { return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg); }
      catch { return ''; }
    };
    const roundPath = (ctx, x, y, w, h, r) => {
      const rr = Math.min(r, w / 2, h / 2);
      ctx.beginPath();
      ctx.moveTo(x + rr, y);
      ctx.arcTo(x + w, y, x + w, y + h, rr);
      ctx.arcTo(x + w, y + h, x, y + h, rr);
      ctx.arcTo(x, y + h, x, y, rr);
      ctx.arcTo(x, y, x + w, y, rr);
      ctx.closePath();
    };
    function truncateCanvasText(ctx, text, maxW) {
      if (ctx.measureText(text).width <= maxW) return text;
      const chars = typeof Intl.Segmenter === 'function'
        ? Array.from(new Intl.Segmenter(undefined, {granularity: 'grapheme'}).segment(text), part => part.segment)
        : Array.from(text);
      let lo = 0, hi = chars.length;
      while (lo < hi) {
        const mid = Math.ceil((lo + hi) / 2);
        const candidate = chars.slice(0, mid).join('') + '…';
        if (ctx.measureText(candidate).width <= maxW) lo = mid;
        else hi = mid - 1;
      }
      return chars.slice(0, lo).join('') + '…';
    }
    function drawClampedText(ctx, text, x, y, maxW, maxPx, minPx, family, weight = 400) {
      let size = maxPx;
      ctx.font = weight + ' ' + size + 'px ' + family;
      while (size > minPx && ctx.measureText(text).width > maxW) {
        size = Math.max(minPx, size - 2);
        ctx.font = weight + ' ' + size + 'px ' + family;
      }
      text = truncateCanvasText(ctx, text, maxW);
      const m = ctx.measureText(text);
      const opticalDx = (ctx.textAlign === 'left' && typeof m.actualBoundingBoxLeft === 'number' && m.actualBoundingBoxLeft < 0)
        ? m.actualBoundingBoxLeft : 0;
      ctx.fillText(text, x + opticalDx, y, maxW);
      return {size, width: Math.min(maxW, m.width)};
    }
    async function renderCollectorCardCanvas(slide, allowSvg = true) {
      await document.fonts.ready;
      const W = 1080, H = 1440, S = 2;
      const canvas = document.createElement('canvas');
      canvas.width = W;
      canvas.height = H;
      const ctx = canvas.getContext('2d');
      const fonts = getComputedStyle(root);
      const lang = root.dataset.language === 'en' ? 'en' : 'zh';
      const fontMap = {
        display: fonts.getPropertyValue('--display').trim() || '"Wrapped Display",sans-serif',
        tall: fonts.getPropertyValue('--tall').trim() || '"Wrapped Tall","Wrapped Poster",sans-serif',
        poster: fonts.getPropertyValue('--poster').trim() || '"Wrapped Poster","Wrapped Display",sans-serif',
        editorial: fonts.getPropertyValue('--editorial').trim() || '"Wrapped Editorial","Wrapped Song",serif',
        aero: fonts.getPropertyValue('--aero').trim() || '"Wrapped Aero","Wrapped Display",sans-serif',
        brush: fonts.getPropertyValue('--brush').trim() || '"Wrapped Brush","Wrapped Song",serif',
        song: fonts.getPropertyValue('--serif').trim() || '"Wrapped Editorial","Wrapped Song",serif',
        serif: fonts.getPropertyValue('--serif').trim() || '"Wrapped Editorial","Wrapped Song",serif',
        mono: fonts.getPropertyValue('--mono').trim() || '"Wrapped Mono",ui-monospace,monospace',
        sans: fonts.getPropertyValue('--sans').trim() || '-apple-system,"PingFang SC",sans-serif',
      };
      const specEl = slide.querySelector('.cc-export-spec');
      let spec = null;
      try { spec = JSON.parse(specEl?.textContent || 'null'); } catch {}
      const isBack = slide.querySelector('.collector-card')?.dataset.flipped === 'true';
      if (isBack) {
        const backPlateImg = await loadImg(extractBgUrl(slide.querySelector('.cc-back-plate')));
        ctx.fillStyle = '#06112b';
        ctx.fillRect(0, 0, W, H);
        if (backPlateImg) ctx.drawImage(backPlateImg, 0, 0, W, H);
        const bk = spec?.back;
        if (bk) {
          const cx = W / 2, maxW = 636;
          ctx.save();
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          const titleTxt = lang === 'en' ? (bk.title_en || bk.title_zh || '') : (bk.title_zh || bk.title_en || '');
          const sigTxt = lang === 'en' ? (bk.sig_en || bk.sig_zh || '') : (bk.sig_zh || bk.sig_en || '');
          if (bk.meta) {
            ctx.fillStyle = '#f6dc96';
            drawClampedText(ctx, bk.meta, cx, 1166, maxW, 24, 16, fontMap.aero, 700);
          }
          if (titleTxt) {
            ctx.fillStyle = '#fdf6e2';
            drawClampedText(ctx, titleTxt, cx, 1210, maxW, 36, 22, fontMap.serif, 700);
          }
          if (sigTxt) {
            ctx.fillStyle = '#a9c5ed';
            drawClampedText(ctx, sigTxt, cx, 1252, maxW, 24, 15, fontMap.editorial, 500);
          }
          ctx.restore();
        }
        return canvas;
      }
      const plateEl = slide.querySelector('.cc-plate');
      const plateImg = await loadImg(extractBgUrl(plateEl));
      ctx.fillStyle = spec?.dark ? '#080c18' : '#faf9f4';
      ctx.fillRect(0, 0, W, H);
      if (plateImg) ctx.drawImage(plateImg, 0, 0, W, H);
      if (!spec || !Array.isArray(spec.slots)) return canvas;

      const pickTxt = obj => (lang === 'en' ? (obj.en || obj.zh || '') : (obj.zh || obj.en || ''));
      const qrImg = await loadImg(extractBgUrl(slide.querySelector('.cc-qr-slot')));
      ctx.textBaseline = 'top';

      for (const sl of spec.slots) {
        if (sl.kind === 'qr') {
          if (!qrImg) continue;
          const qx = sl.x * S, qy = sl.y * S, qs = sl.size * S, pad = Math.round(qs * 0.06);
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(qx, qy, qs, qs);
          ctx.save();
          ctx.imageSmoothingEnabled = false;
          ctx.drawImage(qrImg, qx + pad, qy + pad, qs - pad * 2, qs - pad * 2);
          ctx.restore();
          continue;
        }
        if (sl.kind === 'text') {
          const txt = pickTxt(sl);
          if (!txt) continue;
          const fam = fontMap[sl.ff] || fontMap.sans;
          ctx.save();
          ctx.translate(sl.x * S, sl.y * S);
          if (sl.rot) ctx.rotate(sl.rot * Math.PI / 180);
          ctx.textAlign = sl.align || 'left';
          ctx.fillStyle = sl.color || '#ffffff';
          drawClampedText(ctx, txt, 0, 0, (sl.maxW || 320) * S, sl.fs * S, Math.max(18, sl.fs * S * 0.42), fam, sl.fw || 500);
          ctx.restore();
          continue;
        }
        if (sl.kind === 'pair') {
          const aTxt = pickTxt(sl.a), bTxt = pickTxt(sl.b);
          if (!aTxt && !bTxt) continue;
          const famA = fontMap[sl.a.ff] || fontMap.sans;
          const famB = fontMap[sl.b.ff] || fontMap.sans;
          let fsA = sl.a.fs * S, fsB = sl.b.fs * S, gap = (sl.gap || 8) * S;
          const maxW = (sl.maxW || 320) * S;
          const measurePair = (ta, tb) => {
            ctx.font = (sl.a.fw || 500) + ' ' + fsA + 'px ' + famA;
            const wA = ta ? ctx.measureText(ta).width : 0;
            ctx.font = (sl.b.fw || 500) + ' ' + fsB + 'px ' + famB;
            const wB = tb ? ctx.measureText(tb).width : 0;
            return {wA, wB, total: wA + (ta && tb ? gap : 0) + wB};
          };
          let aDraw = aTxt, bDraw = bTxt;
          let m = measurePair(aDraw, bDraw);
          if (m.total > maxW && m.total > 0) {
            const sc = Math.max(0.40, maxW / m.total);
            fsA *= sc; fsB *= sc; gap *= sc;
            m = measurePair(aDraw, bDraw);
          }
          if (m.total > maxW) {
            let bCap = m.wB;
            if (bDraw) {
              ctx.font = (sl.b.fw || 500) + ' ' + fsB + 'px ' + famB;
              bCap = Math.min(m.wB, aDraw ? maxW * 0.48 : maxW);
              if (m.wB > bCap) bDraw = truncateCanvasText(ctx, bDraw, bCap);
            }
            const curB = bDraw ? (ctx.font = (sl.b.fw || 500) + ' ' + fsB + 'px ' + famB, ctx.measureText(bDraw).width) : 0;
            if (aDraw) {
              const availA = Math.max(24, maxW - (bDraw ? gap + curB : 0));
              ctx.font = (sl.a.fw || 500) + ' ' + fsA + 'px ' + famA;
              aDraw = truncateCanvasText(ctx, aDraw, availA);
            }
            m = measurePair(aDraw, bDraw);
          }
          const drawnW = Math.min(maxW, m.total);
          const startX = sl.align === 'center' ? (sl.x * S - drawnW / 2)
            : (sl.align === 'right' ? (sl.x * S - drawnW) : sl.x * S);
          const baseY = sl.y * S;
          ctx.save();
          ctx.textAlign = 'left';
          ctx.textBaseline = 'alphabetic';
          const baselineY = baseY + fsA * (sl.a.ff === 'tall' ? 0.84 : (sl.a.ff === 'poster' ? 0.88 : 0.92));
          const maxA = bDraw ? Math.max(24, maxW - gap - Math.min(m.wB, maxW * 0.48)) : maxW;
          if (aDraw) {
            ctx.font = (sl.a.fw || 500) + ' ' + fsA + 'px ' + famA;
            ctx.fillStyle = sl.a.color || '#ffffff';
            ctx.fillText(aDraw, startX, baselineY, maxA);
          }
          if (bDraw) {
            const bX = startX + (aDraw ? Math.min(m.wA, maxA) + gap : 0);
            const maxB = Math.max(20, startX + maxW - bX);
            ctx.font = (sl.b.fw || 500) + ' ' + fsB + 'px ' + famB;
            ctx.fillStyle = sl.b.color || '#ffffff';
            ctx.fillText(bDraw, bX, baselineY, maxB);
          }
          ctx.restore();
          continue;
        }
        if (sl.kind === 'brand_row') {
          const txt = pickTxt(sl);
          if (!txt) continue;
          const fam = fontMap[sl.ff] || fontMap.sans;
          const iconSz = (sl.logoSize || 24) * S, gap = (sl.gap || 8) * S, maxW = (sl.maxW || 240) * S;
          let bImg = null;
          if (sl.brand && allowSvg) bImg = await loadImg(brandIconDataUrl(sl.brand, sl.logoColor || sl.color || '#ffffff'));
          const iconSpace = bImg ? (iconSz + gap) : 0;
          let fs = sl.fs * S;
          ctx.font = (sl.fw || 500) + ' ' + fs + 'px ' + fam;
          const availW = Math.max(40, maxW - iconSpace);
          while (fs > 22 && ctx.measureText(txt).width > availW) {
            fs -= 2;
            ctx.font = (sl.fw || 500) + ' ' + fs + 'px ' + fam;
          }
          const drawnTxt = truncateCanvasText(ctx, txt, availW);
          const tw = Math.min(availW, ctx.measureText(drawnTxt).width);
          const total = iconSpace + tw;
          const startX = sl.align === 'center' ? (sl.x * S - total / 2)
            : (sl.align === 'right' ? (sl.x * S - total) : sl.x * S);
          const rowH = Math.max(iconSz, fs * 1.1);
          const ry = sl.y * S;
          if (bImg) ctx.drawImage(bImg, startX, ry + (rowH - iconSz) / 2, iconSz, iconSz);
          ctx.save();
          ctx.textAlign = 'left';
          ctx.textBaseline = 'middle';
          ctx.fillStyle = sl.color || '#ffffff';
          ctx.font = (sl.fw || 500) + ' ' + fs + 'px ' + fam;
          ctx.fillText(drawnTxt, startX + iconSpace, ry + rowH / 2, availW);
          ctx.restore();
        }
      }
      return canvas;
    }

    async function exportCollectorPngBlob(slide) {
      for (const allowSvg of [true, false]) {
        try {
          const canvas = await renderCollectorCardCanvas(slide, allowSvg);
          try {
            const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
            if (blob?.size) return {canvas, blob};
          } catch {}
          // Some in-app browsers only support the synchronous encoder.
          const dataUrl = canvas.toDataURL('image/png');
          if (dataUrl.startsWith('data:image/png;base64,')) return {canvas: dataUrl, blob: null};
        } catch {}
      }
      return null;
    }
    function triggerBlobDownload(blob, filename, dataUrl) {
      const a = document.createElement('a');
      if (!('download' in a)) return false;
      let url;
      try {
        url = blob ? URL.createObjectURL(blob) : dataUrl;
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        return true;
      } catch {
        return false;
      } finally {
        a.remove();
        if (blob && url) setTimeout(() => URL.revokeObjectURL(url), 1500);
      }
    }
    function showCardPreviewModal(canvasOrDataUrl, blob, filename) {
      const en = root.dataset.language === 'en';
      if (!cardPreviewModal) cardPreviewModal = document.createElement('dialog');
      const modal = cardPreviewModal;
      modal.id = 'card-preview-modal';
      modal.setAttribute('aria-labelledby', 'card-preview-hint');
      const sheet = document.createElement('div');
      sheet.className = 'studio-sheet';
      const img = document.createElement('img');
      img.alt = en ? 'AI Wrapped collector card' : '年度 AI 珍藏卡';
      const hint = document.createElement('p');
      hint.id = 'card-preview-hint';
      hint.setAttribute('role', 'status');
      hint.textContent = en ? 'Long-press image to save' : '长按图片保存高清珍藏卡';
      const actions = document.createElement('div');
      actions.className = 'studio-actions';
      const close = document.createElement('button');
      close.className = 'studio-copy';
      close.textContent = en ? 'Close' : '关闭';
      close.onclick = () => closeDialog(modal);
      const download = document.createElement('button');
      download.className = 'studio-copy is-primary';
      download.textContent = en ? 'Download again' : '重新下载';
      download.onclick = () => {
        if (!triggerBlobDownload(blob, filename, img.src)) {
          hint.textContent = en ? 'Long-press or right-click the image to save' : '请长按或右键保存图片';
        }
      };
      modal.onclick = event => { if (event.target === modal) closeDialog(modal); };
      img.src = typeof canvasOrDataUrl === 'string' ? canvasOrDataUrl : canvasOrDataUrl.toDataURL('image/png');
      actions.append(close, download);
      sheet.append(img, hint, actions);
      modal.replaceChildren(sheet);
      if (!modal.isConnected) document.body.appendChild(modal);
      openDialog(modal);
      return hint;
    }
    const flashBtn = (btn, zhText, enText) => {
      const span = btn.querySelector('[data-dl-label], [data-en]') || btn;
      const langKey = root.dataset.language === 'en' ? 'origEn' : 'origZh';
      if (!btn.dataset[langKey]) btn.dataset[langKey] = span.textContent;
      span.textContent = root.dataset.language === 'en' ? enText : zhText;
      clearTimeout(btn._flashTimer);
      btn._flashTimer = setTimeout(() => {
        if (btn === dlBtn) {
          setCollectorFlipped(collectorCardEl?.dataset.flipped === 'true');
          return;
        }
        const rk = root.dataset.language === 'en' ? 'origEn' : 'origZh';
        if (btn.dataset[rk]) span.textContent = btn.dataset[rk];
        else localize(btn);
      }, 1900);
    };
    const cardFilename = () => {
      const cardEl = shareCardSlide.querySelector('.collector-card');
      const rawUser = cardEl?.dataset.user || 'wrapped';
      const uname = rawUser.replace(/^@/, '').replace(/[^\w\u4e00-\u9fff-]+/g, '_') || 'wrapped';
      const cid = (cardEl?.dataset.cardId || '').replace(/[^\w-]+/g, '');
      const isBack = cardEl?.dataset.flipped === 'true';
      const isEn = root.dataset.language === 'en';
      const yr = main.dataset.year || document.body.dataset.year || root.dataset.year || document.title.match(/^(20\d{2})\b/)?.[1] || 'ai';
      return 'ai-wrapped-' + yr + '-' + uname + (cid ? '-' + cid : '') + (isEn ? '-en' : '') + (isBack ? '-back' : '') + '.png';
    };
    const ua = navigator.userAgent;
    const inApp = /MicroMessenger|Weibo|QQ\/|QQBrowser|; wv\b|FBAN|FBAV|Instagram/i.test(ua);
    const mobile = /Android|iPhone|iPad|iPod|Mobile/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    const dlBtn = shareCardSlide.querySelector('[data-card-download]');
    const shareBtn = shareCardSlide.querySelector('[data-card-share]');
    async function handleCardAction(btn) {
      if (btn.disabled) return;
      btn.disabled = true;
      try {
        const pngPromise = exportCollectorPngBlob(shareCardSlide);
        // Safari clipboard write requires initiating ClipboardItem with a live Blob Promise inside click.
        if (btn === shareBtn && !inApp && !mobile && navigator.clipboard?.write && typeof ClipboardItem !== 'undefined' && !navigator.share) {
          try {
            await navigator.clipboard.write([new ClipboardItem({
              'image/png': pngPromise.then(p => { if (!p?.blob) throw new Error('no blob'); return p.blob; }),
            })]);
            flashBtn(shareBtn, shareBtn.dataset.doneZh || '已复制图片 ✓', shareBtn.dataset.doneEn || 'Copied PNG ✓');
            return;
          } catch {}
        }
        const png = await pngPromise;
        if (!png) throw new Error('PNG unavailable');
        const {canvas, blob} = png;
        const fname = cardFilename();
        if (inApp || !blob || (mobile && btn === dlBtn)) {
          showCardPreviewModal(canvas, blob, fname);
        } else if (btn === dlBtn) {
          if (triggerBlobDownload(blob, fname)) flashBtn(btn, '已发起下载', 'Download started');
          else showCardPreviewModal(canvas, blob, fname);
        } else {
          await sharePng(canvas, blob, fname);
        }
      } catch {
        flashBtn(btn, '生成失败，请重试', 'Could not create PNG. Retry');
      } finally {
        btn.disabled = false;
      }
    }
    dlBtn?.addEventListener('click', () => handleCardAction(dlBtn));
    shareBtn?.addEventListener('click', () => handleCardAction(shareBtn));
    async function sharePng(canvas, blob, fname) {
      const cardEl = shareCardSlide.querySelector('.collector-card');
      const uname = cardEl?.dataset.user || '';
      const rarity = cardEl?.dataset.rarity || '';
      const prob = cardEl?.dataset.prob || '';
      const edName = root.dataset.language === 'en' ? (cardEl?.dataset.editionEn || '') : (cardEl?.dataset.editionZh || '');
      const shareUrl = cardEl?.dataset.shareUrl || '';
      const shareSuffix = shareUrl
        ? (root.dataset.language === 'en' ? ' · Open-source: ' + shareUrl : '｜开源免费生成：' + shareUrl)
        : '';
      const shareText = (root.dataset.language === 'en'
        ? ('My AI Wrapped collector card (' + uname + ' · ' + rarity + ' ' + prob + ' ' + edName + ')')
        : ('我的年度 AI 珍藏卡（' + uname + ' · ' + rarity + ' ' + prob + ' ' + edName + '）')) + shareSuffix;
      try {
        const file = new File([blob], fname, {type: 'image/png'});
        if (navigator.share && (!navigator.canShare || navigator.canShare({files: [file]}))) {
          await navigator.share({files: [file], title: document.title, text: shareText});
          return;
        }
      } catch (err) {
        if (err && err.name === 'AbortError') return;
      }
      try {
        if (navigator.clipboard?.write && typeof ClipboardItem !== 'undefined') {
          // Safari requires the PNG Blob Promise to be passed synchronously within the click gesture.
          try {
            await navigator.clipboard.write([new ClipboardItem({'image/png': Promise.resolve(blob)})]);
          } catch {
            await navigator.clipboard.write([new ClipboardItem({'image/png': blob})]);
          }
          flashBtn(shareBtn, shareBtn.dataset.doneZh || '已复制图片 ✓', shareBtn.dataset.doneEn || 'Copied PNG ✓');
          return;
        }
      } catch {}
      const hint = showCardPreviewModal(canvas, blob, fname);
      let copied = false;
      try {
        if (navigator.clipboard?.writeText) {
          await navigator.clipboard.writeText(shareText);
          copied = true;
        }
      } catch {}
      if (copied) hint.textContent += root.dataset.language === 'en' ? ' · Caption copied' : ' · 文案已复制';
    }
  }

  // Bonus Closing Mini-Game Modal: ChatGPT-mesh Flyswatter vs Flying Claude Icons
  const swatSlide = swatModal || $('#swat-game');
  if (swatModal) {
    document.querySelectorAll('[data-open-swat]').forEach(btn => {
      btn.addEventListener('click', () => openDialog(swatModal));
    });
    swatModal.querySelector('.swat-close')?.addEventListener('click', () => {
      stopSwatGame();
      closeDialog(swatModal);
    });
    swatModal.addEventListener('click', e => {
      if (e.target === swatModal) {
        stopSwatGame();
        closeDialog(swatModal);
      }
    });
  }
  if (swatSlide) {
    const arena = swatSlide.querySelector('[data-swat-arena]');
    const layer = swatSlide.querySelector('[data-swat-layer]');
    const fxLayer = swatSlide.querySelector('[data-swat-fx]');
    const paddle = swatSlide.querySelector('[data-swat-paddle]');
    const scoreEl = swatSlide.querySelector('[data-swat-score]');
    const comboEl = swatSlide.querySelector('[data-swat-combo]');
    const timeEl = swatSlide.querySelector('[data-swat-time]');
    const muteBtn = swatSlide.querySelector('[data-swat-mute]');
    const startBtn = swatSlide.querySelector('[data-swat-start]');
    const msgEl = swatSlide.querySelector('[data-swat-msg]');
    const resultEl = swatSlide.querySelector('[data-swat-result]');

    let playing = false, muted = false, raf = 0, lastT = 0, timeLeft = 20, spawnClock = 0;
    let score = 0, combo = 0, maxCombo = 0, bestScore = 0, audioCtx = null;
    const flies = [];
    const quipsZh = ['啪!', '403!', '限流!', '换节点!', '稳住!', '收编!'];
    const quipsEn = ['BONK!', '403!', 'RATE LIMIT!', 'SWATTED!', 'NICE!'];

    const playSwatSfx = (hit, gold, curCombo) => {
      if (muted) return;
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        if (!audioCtx) audioCtx = new AC();
        if (audioCtx.state === 'suspended') audioCtx.resume();
        const now = audioCtx.currentTime;
        // Crisp short filtered noise "啪!"
        const buf = audioCtx.createBuffer(1, Math.floor(audioCtx.sampleRate * 0.055), audioCtx.sampleRate);
        const ch = buf.getChannelData(0);
        for (let i = 0; i < ch.length; i++) ch[i] = (Math.random() * 2 - 1) * Math.exp(-i / (ch.length * 0.28));
        const src = audioCtx.createBufferSource();
        src.buffer = buf;
        const filt = audioCtx.createBiquadFilter();
        filt.type = 'bandpass';
        filt.frequency.value = hit ? 1450 : 620;
        const g = audioCtx.createGain();
        g.gain.setValueAtTime(hit ? 0.24 : 0.12, now);
        g.gain.exponentialRampToValueAtTime(0.001, now + 0.055);
        src.connect(filt).connect(g).connect(audioCtx.destination);
        src.start(now);
        if (hit) {
          const osc = audioCtx.createOscillator();
          const og = audioCtx.createGain();
          osc.type = gold ? 'triangle' : 'sine';
          const baseF = gold ? 780 : Math.min(980, 440 + curCombo * 34);
          osc.frequency.setValueAtTime(baseF, now);
          osc.frequency.exponentialRampToValueAtTime(baseF * 1.45, now + 0.09);
          og.gain.setValueAtTime(0.14, now);
          og.gain.exponentialRampToValueAtTime(0.001, now + 0.11);
          osc.connect(og).connect(audioCtx.destination);
          osc.start(now);
          osc.stop(now + 0.12);
        }
      } catch {}
    };

    const spawnFly = () => {
      const W = arena.clientWidth || 380, H = arena.clientHeight || 300;
      const roll = Math.random();
      const kind = roll < 0.12 ? 'gold' : (roll < 0.38 ? 'fast' : 'normal');
      const size = kind === 'gold' ? 52 : (kind === 'fast' ? 42 : 48);
      const pts = kind === 'gold' ? 3 : (kind === 'fast' ? 2 : 1);
      const spd = kind === 'gold' ? 195 : (kind === 'fast' ? 165 : 108);
      const angle = Math.random() * Math.PI * 2;
      const x = size * 0.7 + Math.random() * Math.max(40, W - size * 1.4);
      const y = size * 0.7 + Math.random() * Math.max(40, H - size * 1.4);
      const node = document.createElement('div');
      node.className = 'swat-target' + (kind === 'fast' ? ' is-fast' : (kind === 'gold' ? ' is-gold' : ''));
      node.innerHTML = '<svg class="brand" data-brand="claude" viewBox="0 0 24 24" aria-hidden="true"><use href="#brand-claude"/></svg>';
      layer.appendChild(node);
      flies.push({
        node, kind, size, pts, x, y,
        vx: Math.cos(angle) * spd, vy: Math.sin(angle) * spd,
        phase: Math.random() * Math.PI * 2, spin: (Math.random() - 0.5) * 240,
        rot: Math.random() * 360, ttl: kind === 'gold' ? 3.2 : 5.5, dead: false,
      });
    };

    const emitFx = (x, y, label, kind) => {
      const ring = document.createElement('i');
      ring.className = 'swat-ring';
      ring.style.setProperty('--fx-x', x.toFixed(1) + 'px');
      ring.style.setProperty('--fx-y', y.toFixed(1) + 'px');
      fxLayer.appendChild(ring);
      setTimeout(() => ring.remove(), 360);
      if (label) {
        const pop = document.createElement('span');
        pop.className = 'swat-pop' + (kind === 'gold' ? ' is-gold' : (kind === 'fast' ? ' is-fast' : ''));
        pop.textContent = label;
        pop.style.setProperty('--fx-x', x.toFixed(1) + 'px');
        pop.style.setProperty('--fx-y', (y - 16).toFixed(1) + 'px');
        fxLayer.appendChild(pop);
        setTimeout(() => pop.remove(), 600);
      }
    };

    const movePaddle = (x, y) => {
      paddle.style.transform = `translate3d(${(x - 41).toFixed(1)}px, ${(y - 44).toFixed(1)}px, 0)`;
    };

    const swatAt = (x, y) => {
      movePaddle(x, y);
      paddle.classList.remove('is-slap');
      void paddle.offsetWidth;
      paddle.classList.add('is-slap');
      clearTimeout(paddle._slapT);
      paddle._slapT = setTimeout(() => paddle.classList.remove('is-slap'), 130);

      let best = null, bestD = Infinity;
      for (const f of flies) {
        if (f.dead) continue;
        const d = Math.hypot(f.x - x, f.y - y);
        const hitR = f.size * 0.72 + 18;
        if (d <= hitR && d < bestD) { best = f; bestD = d; }
      }
      if (best) {
        best.dead = true;
        score += best.pts;
        combo += 1;
        if (combo > maxCombo) maxCombo = combo;
        best.node.classList.add('is-hit');
        best.node.style.transform = `translate3d(${(best.x - best.size / 2).toFixed(1)}px, ${(best.y - best.size / 2).toFixed(1)}px, 0) scale(1.42, 0.28)`;
        setTimeout(() => best.node.remove(), 190);
        const en = root.dataset.language === 'en';
        const pool = en ? quipsEn : quipsZh;
        const lbl = best.kind === 'gold' ? 'OPUS +3!'
          : (combo >= 5 && combo % 5 === 0 ? (en ? `COMBO ×${combo}!` : `连击 ×${combo}!`)
            : pool[Math.floor(Math.random() * pool.length)]);
        emitFx(best.x, best.y, lbl, best.kind);
        playSwatSfx(true, best.kind === 'gold', combo);
        scoreEl.textContent = String(score);
        comboEl.textContent = '×' + combo;
        if (flies.filter(f => !f.dead).length < 3) spawnFly();
      } else {
        combo = 0;
        comboEl.textContent = '×0';
        emitFx(x, y, '', 'miss');
        playSwatSfx(false, false, 0);
      }
    };

    const endRound = (cancelled = false) => {
      playing = false;
      cancelAnimationFrame(raf);
      swatSlide.dataset.playing = 'false';
      for (const f of flies) f.node.remove();
      flies.length = 0;
      paddle.style.transform = 'translate3d(-200px, -200px, 0)';
      if (!cancelled) {
        if (score > bestScore) bestScore = score;
        const en = root.dataset.language === 'en';
        const rankZh = score >= 36 ? 'Anthropic 噩梦' : (score >= 22 ? '苍蝇拍战神' : (score >= 10 ? '403 终结者' : '佛系围观'));
        const rankEn = score >= 36 ? 'Swatter Legend' : (score >= 22 ? 'Rate-Limit Slayer' : (score >= 10 ? '403 Hunter' : 'Zen Observer'));
        resultEl.hidden = false;
        resultEl.textContent = en
          ? `${score} pts · Max ×${maxCombo} · ${rankEn}`
          : `${score} 分 · 最高连击 ×${maxCombo} ·「${rankZh}」`;
        msgEl.textContent = en
          ? `Best: ${bestScore} pts. Ready for another 20s sprint?`
          : `个人最高 ${bestScore} 分 · 再来一局继续拍飞 403？`;
        startBtn.textContent = en ? 'Play again' : '再来一局';
      }
    };
    stopSwatGame = () => { if (playing) endRound(true); };

    const tick = now => {
      if (!playing) return;
      const dt = Math.min(0.05, (now - lastT) / 1000);
      lastT = now;
      timeLeft = Math.max(0, timeLeft - dt);
      timeEl.textContent = timeLeft.toFixed(1) + 's';
      if (timeLeft <= 0) { endRound(false); return; }

      spawnClock -= dt;
      const alive = flies.filter(f => !f.dead).length;
      if (spawnClock <= 0 && alive < 6) {
        spawnFly();
        spawnClock = Math.max(0.36, 0.72 - (20 - timeLeft) * 0.015);
      }
      const W = arena.clientWidth || 380, H = arena.clientHeight || 300;
      for (let i = flies.length - 1; i >= 0; i--) {
        const f = flies[i];
        if (f.dead) { flies.splice(i, 1); continue; }
        f.ttl -= dt;
        if (f.ttl <= 0) { f.node.remove(); flies.splice(i, 1); continue; }
        f.phase += dt * (f.kind === 'fast' ? 7.5 : 4.2);
        f.x += (f.vx + Math.cos(f.phase) * 58) * dt;
        f.y += (f.vy + Math.sin(f.phase * 1.3) * 58) * dt;
        const pad = f.size * 0.55;
        if (f.x < pad) { f.x = pad; f.vx = Math.abs(f.vx); }
        else if (f.x > W - pad) { f.x = W - pad; f.vx = -Math.abs(f.vx); }
        if (f.y < pad) { f.y = pad; f.vy = Math.abs(f.vy); }
        else if (f.y > H - pad) { f.y = H - pad; f.vy = -Math.abs(f.vy); }
        f.rot += f.spin * dt;
        f.node.style.transform = `translate3d(${(f.x - f.size / 2).toFixed(1)}px, ${(f.y - f.size / 2).toFixed(1)}px, 0) rotate(${f.rot.toFixed(1)}deg)`;
      }
      raf = requestAnimationFrame(tick);
    };

    const startRound = () => {
      score = 0; combo = 0; maxCombo = 0; timeLeft = 20.0; spawnClock = 0.25;
      scoreEl.textContent = '0';
      comboEl.textContent = '×0';
      timeEl.textContent = '20.0s';
      resultEl.hidden = true;
      for (const f of flies) f.node.remove();
      flies.length = 0;
      playing = true;
      swatSlide.dataset.playing = 'true';
      for (let i = 0; i < 4; i++) spawnFly();
      lastT = performance.now();
      raf = requestAnimationFrame(tick);
    };

    startBtn?.addEventListener('click', e => { e.stopPropagation(); startRound(); });
    muteBtn?.addEventListener('click', e => {
      e.stopPropagation();
      muted = !muted;
      muteBtn.setAttribute('aria-pressed', String(muted));
      muteBtn.textContent = muted ? '🔇' : '🔊';
    });
    arena?.addEventListener('pointermove', e => {
      if (!playing) return;
      e.stopPropagation();
      const r = arena.getBoundingClientRect();
      movePaddle(e.clientX - r.left, e.clientY - r.top);
    });
    arena?.addEventListener('pointerdown', e => {
      if (!playing) return;
      e.stopPropagation();
      const r = arena.getBoundingClientRect();
      swatAt(e.clientX - r.left, e.clientY - r.top);
    });
  }

  // Offline studio modal (Scheme 1 epilogue Skill pickup + one-click copy + user-initiated Star link).
  async function copyOfflineText(text, fallbackContainer) {
    let ok = false;
    fallbackContainer?.querySelector('textarea')?.remove();
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        ok = true;
      }
    } catch {}
    if (!ok) {
      const host = fallbackContainer || document.body;
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.readOnly = true;
      if (!fallbackContainer) {
        ta.className = 'sr-copy-buf';
      } else {
        ta.setAttribute('aria-label', root.dataset.language === 'en' ? 'Select and copy' : '请选择并复制');
      }
      host.appendChild(ta);
      ta.focus();
      ta.select();
      try { ok = document.execCommand('copy'); } catch {}
      if (!ok && fallbackContainer) return false; // Keep the selected text available for manual copying.
      ta.remove();
    }
    return ok;
  }

  function flashButtonLabel(btn, zhMsg, enMsg) {
    const label = btn.querySelector('[data-en]') || btn;
    if (label.hasAttribute('data-en')) {
      if (!sourceText.has(label)) {
        sourceText.set(label, {
          text: label.textContent,
          label: label.getAttribute('aria-label'),
          title: label.getAttribute('title'),
        });
      }
    } else if (!btn.dataset.origText) {
      btn.dataset.origText = label.textContent;
    }
    activeFlash.set(label, { zh: zhMsg, en: enMsg });
    label.textContent = root.dataset.language === 'en' ? enMsg : zhMsg;
    clearTimeout(btn._flashTimer);
    btn._flashTimer = setTimeout(() => {
      activeFlash.delete(label);
      if (label.hasAttribute('data-en')) localize(btn);
      else if (btn.dataset.origText) label.textContent = btn.dataset.origText;
    }, 1800);
  }

  document.querySelectorAll('[data-open-url]').forEach(btn => {
    btn.addEventListener('click', async () => {
      const url = btn.dataset.openUrl || btn.dataset.copy || '';
      if (!url) return;
      const inWeChat = /\bMicroMessenger\b/i.test(navigator.userAgent || '');
      let opened = false;
      if (!inWeChat) {
        try {
          window.open(url, '_blank', 'noopener,noreferrer');
          opened = true;
        } catch {}
      }
      if (opened) {
        flashButtonLabel(btn, btn.dataset.openedZh || '已打开链接 ✓', btn.dataset.openedEn || 'Opened ✓');
        return;
      }
      const fallbackHost = btn.closest('#studio-modal') ? studioModal?.querySelector('.studio-sheet') : null;
      const copied = await copyOfflineText(btn.dataset.copy || url, fallbackHost);
      if (copied) {
        flashButtonLabel(btn, btn.dataset.copiedZh || '已复制链接 ✓', btn.dataset.copiedEn || 'Copied ✓');
      } else if (studioModal && !isOpen(studioModal)) {
        openDialog(studioModal);
      }
    });
  });

  if (studioModal) {
    document.querySelectorAll('[data-open-studio]').forEach(btn => {
      btn.addEventListener('click', () => {
        openDialog(studioModal);
      });
    });
    studioModal.querySelector('.studio-close')?.addEventListener('click', () => closeDialog(studioModal));
    studioModal.addEventListener('click', e => {
      if (e.target === studioModal) closeDialog(studioModal);
    });
    studioModal.querySelectorAll('.studio-copy:not([data-open-url])').forEach(btn => {
      btn.addEventListener('click', async () => {
        const text = btn.dataset.copy || '';
        const ok = await copyOfflineText(text, studioModal.querySelector('.studio-sheet'));
        if (!ok) return;
        btn.focus();
        flashButtonLabel(btn, btn.dataset.copiedZh || '已复制', btn.dataset.copiedEn || 'Copied');
      });
    });
  }

  main.addEventListener('click',event => {
    const button = event.target.closest('.issue-toggle');
    if (button) readEdition(button.closest('.slide'));
  });
  languageButton.onclick = () => {
    resetMotion();
    clearTilt();
    for (const slide of slides) settleNumbers(slide);
    setLanguage(root.dataset.language === 'en' ? 'zh' : 'en');
    sizeArt();
    if (story) setPager();
  };
  let lastRepeatAt = 0;
  addEventListener('keydown', event => {
    const popup = [studioModal, swatModal, cardPreviewModal].find(isOpen);
    if (popup) {
      if (event.key === 'Escape') {
        event.preventDefault();
        if (popup === swatModal) stopSwatGame();
        closeDialog(popup);
      }
      return;
    }
    if (event.key === 'Escape' && isOpen(theater)) {
      event.preventDefault();
      return dismiss(story, index);
    }
    if (event.key === 'Escape') {
      let issue = story ? slides[index] : event.target.closest?.('.slide');
      if (!story && (!issue || !issue.matches('.reader-page[data-has-dispatch]'))) {
        const openDispatches = slides.filter(s => s.matches('.reader-page[data-has-dispatch]'));
        if (openDispatches.length) {
          issue = openDispatches.find(s => active.has(s)) || openDispatches[0];
        }
      }
      if (issue?.matches('.reader-page[data-has-dispatch]')) return readEdition(issue);
    }
    if (isOpen(theater) || !story || event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.key === 'Escape') return mode(false);
    if (event.code === 'Space' && event.target.closest('button:focus-visible, [role=button]:focus-visible')) return;
    const delta = ['ArrowRight','ArrowDown',' '].includes(event.key) ? 1
      : ['ArrowUp','ArrowLeft'].includes(event.key) ? -1 : 0;
    if (delta) {
      event.preventDefault();
      const now = performance.now();
      if (event.repeat && now - lastRepeatAt < 260) return;
      lastRepeatAt = now;
      step(delta,['ArrowDown','ArrowUp'].includes(event.key)?'y':'x');
    }
  });
  for (const event of ['pointerdown','touchstart','keydown']) {
    addEventListener(event, e => {
      if (e.target && e.target.closest && e.target.closest('#story, .jumps')) return;
      preferred = -1;
      pendingJump.target = -1;
    }, {passive:true});
  }
  slides.forEach(slide => {
    slide.querySelectorAll('.rise').forEach((el, i) => el.style.setProperty('--order', Math.min(i,9)));
  });
  root.classList.add('interactive');
  if (params.get('skipIntro') === '1') mode(false);
  else {
    root.classList.add('intro-pending');
    playIntro();
  }
  function syncPlayback() {
    if (document.hidden) { finishDrag(null, true); stopSwatGame(); }
    for (const slide of slides) syncVideos(slide,slide.classList.contains('onstage') && !isOpen(theater));
    syncVideos(theater,isOpen(theater));
    syncStage();
  }
  document.addEventListener('visibilitychange',syncPlayback);
  onMediaChange(reduced, () => {
    if (reduced.matches) {
      resetMotion();
      curtainMotion?.finish();
      document.getAnimations().forEach(a=>a.cancel());
      slides.forEach(s=>{ s.classList.remove('entering'); settleNumbers(s); });
      if (shareCardSlide) finishUnseal(shareCardSlide, true);
      if (isOpen(theater)) ready();
    }
    if (story) setPager();
    syncPlayback();
  });
})();
