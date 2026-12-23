(() => {
  'use strict';
  const $ = selector => document.querySelector(selector);
  const root = document.documentElement;
  const slides = Array.from(document.querySelectorAll('.slide'));
  const monthLinks = Array.from(document.querySelectorAll('.jumps button'));
  const params = new URLSearchParams(location.search);
  const target = slides.find(slide => slide.id === params.get('card'));
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const theater = $('#intro-theater');
  const flip = $('.flip-card');
  const spring = 'cubic-bezier(0.22, 1, 0.36, 1)';
  const number = new Intl.NumberFormat('en-US');
  let index = 0, preferred = -1;
  let story = false;
  let introFrame = 0;
  let countFrame = 0;
  let exitMotion, enterMotion, curtainMotion, observer, preflight;
  const active = new Map();
  const fitted = new WeakMap();
  let geometry;

  // Keep the artwork's coordinate system fixed. Only size it on entry and resize.
  function sizeArt() {
    const w = root.clientWidth;
    const h = window.innerHeight;
    if (theater.open) return;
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
    geometry = [z, length, story].join('/');
    fitText([target || slides[index], ...active.keys()]);
  }

  // Batch reads before writes. No geometry reads in the animation callbacks.
  function fitText(cards) {
    cards = [...new Set(cards)].filter(s => fitted.get(s) !== geometry);
    for (const slide of cards) {
      if (fitted.has(slide)) {
        slide.classList.remove('compact');
        slide.querySelector('article').style.removeProperty('font-size');
      }
      fitted.set(slide, geometry);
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
  }

  function pickTheme(name) {
    $('#finale').dataset.swatch = name;
    document.querySelectorAll('.themes button').forEach(b => {
      b.setAttribute('aria-pressed', String(name === b.dataset.theme));
    });
  }
  function showSide(back) {
    flip.setAttribute('aria-pressed', String(back));
    $('.side-a').setAttribute('aria-hidden', String(back));
    $('.side-b').setAttribute('aria-hidden', String(!back));
    $('.flip-toggle span').textContent = back ? '回到第一句提问' : '看看第一个偏爱';
  }
  pickTheme(['red', 'green'].includes(params.get('theme')) ? params.get('theme') : 'blue');
  showSide(params.get('side') === 'B');
  let resizeFrame;
  addEventListener('resize', () => {
    cancelAnimationFrame(resizeFrame);
    resizeFrame = requestAnimationFrame(sizeArt);
  });
  if (target) {
    root.classList.add('export');
    target.classList.add('export-target','seen');
    sizeArt();
    document.fonts.ready.then(() => {
      fitted.delete(target);
      sizeArt();
    });
    return;
  }

  // The final value always reserves its space. Each transient strip contains
  // ten static glyphs, so a frame changes only composite transforms and opacity.
  function makeDisplay(el, finalText) {
    const tray = document.createElement('span');
    tray.className = 'digit-tray';
    tray.setAttribute('aria-hidden', 'true');
    const slots = Array.from(finalText, ch => {
      const slot = document.createElement('span');
      const digit = /[0-9]/.test(ch);
      slot.textContent = digit ? '0\n1\n2\n3\n4\n5\n6\n7\n8\n9' : ch;
      tray.append(slot);
      return {slot, digit, previous: null};
    });
    el.append(tray);
    el.classList.add('counting');
    return {
      draw(text) {
        const filled = text.padStart(slots.length);
        slots.forEach((cell,i) => {
          const ch = filled[i];
          if (cell.previous === ch) return;
          if (!cell.previous || ch === ' ' || cell.previous === ' ') {
            cell.slot.style.opacity = ch === ' ' ? 0 : 1;
          }
          if (cell.digit && ch !== ' ') cell.slot.style.transform = 'translate3d(0,-'+ch+'00%,0)';
          cell.previous = ch;
        });
      },
      finish() {
        tray.remove();
        el.classList.remove('counting');
      }
    };
  }
  const counters = Array.from(document.querySelectorAll('.counter'));
  const totals = counters.map(c => Number(c.dataset.count));
  let displays = [], percentDisplay;
  function settleNumbers() {
    cancelAnimationFrame(countFrame);
    displays.forEach(d => d.finish());
    displays = [];
  }
  function countUp() {
    settleNumbers();
    if (reduced.matches) return;
    displays = counters.map(c => makeDisplay(c, c.dataset.final));
    const start = performance.now();
    function frame(now) {
      const p = Math.min(1, Math.max(0, (now-start)/1380));
      const eased = 1 - Math.pow(1-p, 5);
      displays.forEach((d,i) => d.draw(number.format(Math.round(totals[i] * eased))));
      if (p < 1) countFrame = requestAnimationFrame(frame);
      else settleNumbers();
    }
    frame(start);
  }

  // Lazily hydrate deduplicated base64 4090 Cycles loops into blob URLs so off-screen slides cost zero GPU.
  let cinemaPayloads = null;
  const cinemaUrls = new Map();
  function getLoopUrl(key) {
    if (cinemaUrls.has(key)) return cinemaUrls.get(key);
    if (cinemaPayloads === null) {
      const node = $('#cinema-3d');
      try { cinemaPayloads = node ? JSON.parse(node.textContent || '{}') : {}; }
      catch { cinemaPayloads = {}; }
    }
    const b64 = cinemaPayloads[key];
    if (!b64) return '';
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const url = URL.createObjectURL(new Blob([bytes], {type: 'video/mp4'}));
    cinemaUrls.set(key, url);
    return url;
  }
  function syncVideos(container, shouldPlay) {
    if (!container) return;
    const allow = shouldPlay && !reduced.matches;
    for (const v of container.querySelectorAll('video.cinema-bg')) {
      if (allow) {
        v.muted = true;
        v.loop = true;
        v.playsInline = true;
        if (!v.dataset.bound) {
          v.dataset.bound = '1';
          v.addEventListener('playing', () => {
            v.classList.add('is-playing');
            v.parentElement?.classList.add('has-video');
          });
          v.addEventListener('canplay', () => {
            if (!reduced.matches && v.paused && v.closest('.onstage,dialog[open]')) {
              v.play().catch(() => {});
            }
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
    slide.classList.add('onstage');
    syncVideos(slide, true);
    if (slide.classList.contains('seen')) return;
    slide.classList.add('seen');
    if (!reduced.matches) slide.classList.add('entering');
    if (slide.id === 'numbers') countUp();
  }
  function pause(slide) {
    slide.classList.remove('onstage','entering');
    syncVideos(slide, false);
    if (slide.id === 'numbers') settleNumbers();
  }
  function highlightMonth() {
    for (const b of monthLinks) {
      if (b.dataset.to === slides[index].id) b.setAttribute('aria-current','true');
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
      if (!story && !theater.open) fitText(entries.filter(e => e.isIntersecting).map(e => e.target));
    }, {rootMargin:'220px 0px'});
    observer = new IntersectionObserver(entries => {
      if (story || theater.open) return;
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
        preferred = -1;
      }
      highlightMonth();
    }, {rootMargin: '-'+$('nav').offsetHeight+'px 0px 0px', threshold: [0,.1,.25,.4,.5,.6,.75,.9,1]});
    slides.forEach(slide => {
      preflight.observe(slide);
      observer.observe(slide);
    });
  }
  function resetMotion() {
    if (exitMotion) exitMotion.cancel();
    if (enterMotion) enterMotion.cancel();
    document.querySelectorAll('.leaving').forEach(el => el.classList.remove('leaving'));
  }
  function setPager() {
    $('#previous').disabled = index === 0;
    $('#next').disabled = index === slides.length - 1;
    $('.location').textContent = (index+1) + ' / ' + slides.length + '　' + slides[index].getAttribute('aria-label');
    $('.progress i').style.transform = 'scaleX(' + (index+1)/slides.length + ')';
  }
  function turn(next) {
    if (next < 0 || next >= slides.length || next === index || !story) return;
    resetMotion();
    const previous = slides[index], current = slides[next], sign = Math.sign(next-index);
    index = next;
    if (previous.contains(document.activeElement)) document.activeElement.blur();
    pause(previous);
    previous.classList.remove('current');
    previous.inert = true;
    current.classList.add('current');
    current.inert = false;
    fitText([current]);
    reveal(current);
    if (!reduced.matches) {
      previous.classList.add('leaving');
      const slide = percent => 'translate3d('+ (sign*percent) +'%,0,0)';
      exitMotion = previous.animate([{transform: slide(0), opacity: 1}, {transform: slide(-16), opacity: 0}],
        {duration: 510, easing: spring});
      enterMotion = current.animate([{transform: slide(18), opacity: 0}, {transform: slide(0), opacity: 1}],
        {duration: 620, easing: spring});
      exitMotion.onfinish = () => previous.classList.remove('leaving');
    }
    setPager();
  }
  function moveTo(n, smooth) {
    if (n < 0) return;
    if (story) return turn(n);
    preferred = index = n;
    slides[n].scrollIntoView({behavior: smooth && !reduced.matches ? 'smooth' : 'instant', block: 'start'});
    highlightMonth();
  }
  function mode(isStory, n = index) {
    observer?.disconnect();
    preflight?.disconnect();
    active.clear();
    resetMotion();
    story = isStory;
    index = n;
    root.classList.toggle('story-mode', story);
    root.classList.toggle('scroll-mode', !story);
    $('#story').setAttribute('aria-pressed',String(story));
    $('#scroll').setAttribute('aria-pressed',String(!story));
    slides.forEach((slide,i) => {
      slide.classList.toggle('current', story && n === i);
      slide.inert = story && n !== i;
      pause(slide);
    });
    sizeArt();
    if (story) {
      window.scrollTo(0, 0);
      reveal(slides[n]);
      setPager();
    } else {
      moveTo(n, false);
      observe();
    }
  }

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
    if (!theater.open) theater.showModal();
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
    theater.close();
    if (!reduced.matches && theater.classList.contains('ready')) {
      // Release modal focus immediately. Only its non-interactive image dissolves.
      theater.inert = true;
      theater.classList.add('closing');
      curtainMotion = theater.animate([{opacity:1,transform:'none'}, {opacity:0,transform:'scale(1.04)'}],
        {duration:460,easing:spring});
      curtainMotion.onfinish = () => theater.classList.remove('closing');
    }
    mode(useStory,n);
    if (!reduced.matches) {
      slides[n].animate([{opacity:.42,transform:'translate3d(0,8px,0)'},{opacity:1,transform:'none'}],
        {duration:510,easing:spring});
    }
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
  }
  $('#skip').onclick = () => dismiss(story,index);
  $('#start').onclick = () => dismiss(true,0);
  $('#panorama').onclick = () => dismiss(false,slides.indexOf($('#month-01')));
  theater.oncancel = event => { event.preventDefault(); dismiss(story,index); };
  $('#replay').onclick = playIntro;
  $('#previous').onclick = () => turn(index-1);
  $('#next').onclick = () => turn(index+1);
  $('#story').onclick = () => { if (!story) mode(true); };
  $('#scroll').onclick = () => { if (story) mode(false); };
  flip.onclick = $('.flip-toggle').onclick = () => showSide(flip.getAttribute('aria-pressed') !== 'true');
  document.querySelectorAll('[data-to]').forEach(button => {
    button.onclick = () => moveTo(slides.findIndex(s => s.id === button.dataset.to), true);
  });
  document.querySelectorAll('[data-theme]').forEach(b => b.onclick = () => pickTheme(b.dataset.theme));
  addEventListener('keydown', event => {
    if (theater.open || !story || event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.key === 'Escape') return mode(false);
    if (event.code === 'Space' && event.target.closest('.current button:focus-visible')) return;
    const delta = ['ArrowRight','ArrowDown',' '].includes(event.key) ? 1
      : ['ArrowUp','ArrowLeft'].includes(event.key) ? -1 : 0;
    if (delta) { event.preventDefault(); turn(index+delta); }
  });
  // A manual gesture can interrupt a smooth month jump before it gets there.
  for (const event of ['wheel','pointerdown','touchstart','keydown']) {
    addEventListener(event, () => { preferred = -1; }, {passive:true});
  }
  let touch;
  const main = $('main');
  main.addEventListener('touchstart', event => {
    touch = story && event.touches.length === 1 ? event.touches[0] : null;
  }, {passive:true});
  main.addEventListener('touchcancel', () => { touch = null; }, {passive:true});
  main.addEventListener('touchend', event => {
    if (!touch || !story) return;
    const end = event.changedTouches[0];
    const x = touch.clientX-end.clientX, y = touch.clientY-end.clientY;
    touch = null;
    const distance = Math.abs(x) > Math.abs(y) ? x : y;
    if (Math.abs(distance) > 42) turn(index+Math.sign(distance));
  }, {passive:true});
  slides.forEach(slide => {
    slide.querySelectorAll('.rise').forEach((el, i) => el.style.setProperty('--order', Math.min(i,9)));
  });
  root.classList.add('interactive');
  if (params.get('skipIntro') === '1') mode(false);
  else playIntro();
  reduced.addEventListener('change', () => {
    if (!reduced.matches) return;
    resetMotion();
    curtainMotion?.finish();
    slides.forEach(s => { s.classList.remove('entering'); syncVideos(s, false); });
    syncVideos(theater, false);
    settleNumbers();
    if (theater.open) ready();
  });
})();
