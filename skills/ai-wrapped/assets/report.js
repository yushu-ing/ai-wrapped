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
  const main = $('main');
  const stage = $('#webgl-stage');
  let flight;
  let index = 0, preferred = -1;
  let story = false;
  let introFrame = 0;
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
    geometry = [z, length, story, root.dataset.language].join('/');
    flight?.resize();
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

  function setLanguage(requested) {
    const language = ['zh', 'en'].includes(requested) ? requested
      : /^en\b/i.test(navigator.language || '') ? 'en' : 'zh';
    root.dataset.language = language;
    document.querySelectorAll('[data-lang]').forEach(b => {
      b.setAttribute('aria-pressed',String(b.dataset.lang === language));
    });
    document.querySelectorAll('.reader-page').forEach(s => {
      s.lang = language === 'zh' ? 'zh-CN' : 'en';
      const m = Number(s.id.slice(-2));
      s.setAttribute('aria-label', language === 'zh' ? m+' 月科技新闻' : 'AI Dispatch · '+s.id.slice(-2));
    });
  }
  setLanguage(params.get('lang'));

  // Swap the article body with its inert template. The poster keeps its own
  // data, controls and page number, and never duplicates an active story.
  function swapEdition(slide) {
    const template = document.getElementById('edition-'+slide.id);
    if (!template) return;
    const article = slide.querySelector('article');
    const previous = Array.from(article.children);
    article.replaceChildren(template.content);
    template.content.replaceChildren(...previous);
    [slide.dataset.layout, template.dataset.layout] = [template.dataset.layout, slide.dataset.layout];
    const reading = slide.classList.toggle('reader-page');
    slide.classList.toggle('month',!reading);
    if (reading) {
      slide.dataset.posterLabel = slide.getAttribute('aria-label');
      slide.dataset.posterTurn = slide.dataset.transition;
      slide.dataset.transition = 'page-flip';
    } else {
      slide.removeAttribute('lang');
      slide.setAttribute('aria-label',slide.dataset.posterLabel);
      slide.dataset.transition = slide.dataset.posterTurn;
    }
    slide.classList.remove('compact');
    article.style.removeProperty('font-size');
    fitted.delete(slide);
    setLanguage(root.dataset.language);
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
  document.fonts.ready.then(() => {
    for (const s of slides) fitted.delete(s);
    sizeArt();
  });
  if (target) {
    if (params.get('edition') === 'full') swapEdition(target);
    root.classList.add('export');
    target.classList.add('export-target','seen');
    sizeArt();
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
        const swatch = slide.id === 'finale' ? slide.dataset.swatch : '';
        const moods = {
          blue:['#2868fc','#a89aff'], green:['#0ba788','#99f6cd'], red:['#ed224e','#fa8da8'],
          opening:['#5c48df','#ec90ff'], clock:['#7551e1','#d68cff'], apps:['#2868fc','#a89aff'],
          numbers:['#1089aa','#67ffc3'], heatmap:['#0d968e','#8ef6cd'], seasons:['#0f9480','#83c8f7'],
          persona:['#0a9b78','#76e9ad'], words:['#ba1760','#ff90b5'], crowns:['#cb215e','#ffd36d'],
          starship:['#ff682c','#ffd08c'], 'ada-stinger':['#3682ff','#acdfff']
        };
        const tones = moods[swatch || slide.id] || (slide.classList.contains('month') ?
          [slide.style.getPropertyValue('--base'),slide.style.getPropertyValue('--accent')] : moods.blue);
        palette = tones.flatMap(rgb);
        launch = slide.id === 'starship';
        epilogue = slide.id === 'ada-stinger';
        brightness = launch ? 1.45 : epilogue ? .68 : slide.id === 'cover' ? .58 : .96;
        canvas.dataset.mood = swatch || slide.id;
      },
      surge(direction, sign, style) {
        axis = direction === 'y' ? [0,sign] : [sign,0];
        const thrust = style === 'warp-zoom' ? 49 : style === 'page-flip' ? 24 : 33;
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
    surface = slide?.querySelector('.flip-scene,.emblem,.content > .seasons,.reader-page .paper');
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
    if (!raf && !document.hidden && !reduced.matches && !theater.open) raf = requestAnimationFrame(motionTick);
  }
  function syncStage(inTransit = false) {
    const enabled = !reduced.matches && !document.hidden && !theater.open && (story || active.size > 0);
    // The reading surface keeps its original contrast, even in a two-column panorama.
    const print = story ? slides[index].classList.contains('reader-page')
      : Array.from(active.keys()).some(s=>s.classList.contains('reader-page'));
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
    if (reduced.matches || theater.open || !e.isPrimary) return;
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
  function videoVisible(v) {
    return !document.hidden && !reduced.matches && !!v.closest('.onstage,dialog[open]') &&
      !v.closest('dialog.ready .recording');
  }
  function syncVideos(container, shouldPlay) {
    if (!container) return;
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
    if (!reduced.matches) {
      slide.classList.add('entering');
      countUp(slide);
    }
  }
  function pause(slide) {
    slide.classList.remove('onstage','entering');
    syncVideos(slide,false);
    settleNumbers(slide);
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
      syncStage();
    }, {rootMargin: '-'+$('nav').offsetHeight+'px 0px 0px', threshold: [0,.1,.25,.4,.5,.6,.75,.9,1]});
    slides.forEach(slide => {
      preflight.observe(slide);
      observer.observe(slide);
    });
  }
  let drag = null, dragFrame = 0, snapMotion, wheelGesture;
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
    $('.location').textContent = position+'　'+slides[index].getAttribute('aria-label');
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
  // A coarse canvas is enough for square grains. The wipe owns one rAF only
  // during its turn, and holds no screenshot or readback of the private slide.
  const overlay = $('#transition-stage');
  let overlayFrame = 0;
  function clearOverlay() {
    cancelAnimationFrame(overlayFrame);
    overlayFrame = 0;
    if (!overlay.dataset.effect) return;
    delete overlay.dataset.effect;
    overlay.width = overlay.height = 1;
  }
  function startWipe(style, axis, sign, duration) {
    const ctx = overlay.getContext('2d',{alpha:true});
    if (!ctx) return;
    const pixel = style === 'pixel-dissolve';
    const unit = Math.max(12,Math.sqrt(innerWidth*innerHeight/2100));
    const columns = Math.ceil(innerWidth/unit), rows = Math.ceil(innerHeight/unit);
    const w = overlay.width = pixel ? columns*6 : Math.min(innerWidth,1420);
    const h = overlay.height = pixel ? rows*6 : Math.round(w*innerHeight/innerWidth);
    overlay.dataset.effect = style;
    const tiles = [];
    if (pixel) {
      for (let y=0;y<rows;y++) {
        for (let x=0;x<columns;x++) {
          const along = axis === 'y' ? y/rows : x/columns;
          const across = axis === 'y' ? x/columns : y/rows;
          const noise = Math.random();
          const start = .38*(sign>0 ? 1-along : along) + .105*noise + .06*Math.sin(across*6.28);
          tiles.push({x:x*6,y:y*6,start,noise});
        }
      }
    }
    // The dense wave darkens the outgoing art. Behind its crest, bright chips
    // shrink into cool ash and drift away in the direction of the gesture.
    function mosaic(t) {
      for (const {x,y,start,noise} of tiles) {
        const progress = (t-start)/.45;
        if (progress <= 0 || progress >= 1) continue;
        const swell = Math.sin(Math.PI*progress);
        const dust = Math.max(0,progress-.51)*2;
        const size = Math.ceil(6*Math.min(1,swell*1.55)*(1-dust*.38));
        const lift = Math.round(dust*dust*(4+noise*13))*sign;
        const u = x+((6-size)>>1)-(axis==='x' ? lift : 0);
        const v = y+((6-size)>>1)-(axis==='y' ? lift : 0);
        ctx.globalAlpha = swell*(.68+.31*noise);
        ctx.fillStyle = noise > .94 ? '#c9e2ff' : noise > .81 ? '#748bb5' :
          noise > .52 ? '#293960' : noise > .23 ? '#142247' : '#08132d';
        ctx.fillRect(u,v,size,size);
        if (noise>.82 && dust>.12) {
          ctx.fillStyle = '#f0f7ff';
          ctx.fillRect(u+size+1,v-3,1,1);
        }
      }
    }
    function iris(t) {
      const p = t < .37 ? 1-t/.37 : (t-.37)/.63;
      const r = Math.hypot(w,h)*.58*p*p*(3-2*p);
      const drift = sign*Math.sin(t*Math.PI)*.05;
      const x = w*(.5+(axis==='x' ? drift : 0)), y = h*(.5+(axis==='y' ? drift : 0));
      ctx.globalAlpha = .98;
      ctx.fillStyle = '#070e25';
      ctx.beginPath();
      ctx.rect(0,0,w,h);
      ctx.arc(x,y,r,0,Math.PI*2);
      ctx.fill('evenodd');
      for (let i=0;i<4;i++) {
        ctx.beginPath();
        ctx.arc(x,y,r+i*6,0,2*Math.PI);
        ctx.lineWidth = i===0 ? 2.5 : 1;
        ctx.globalAlpha = .85/(i+1);
        ctx.strokeStyle = i===0 ? '#ebf2ff' : '#77caff';
        ctx.stroke();
      }
    }
    const start = performance.now();
    function wipe(now) {
      const t = Math.max(0,(now-start)/duration);
      if (t >= 1) return clearOverlay();
      ctx.clearRect(0,0,w,h);
      if (pixel) mosaic(t);
      else iris(t);
      overlayFrame = requestAnimationFrame(wipe);
    }
    overlayFrame = requestAnimationFrame(wipe);
  }

  // The first keyframes reuse the exact pose painted during the drag. The
  // destination then chooses its own camera path, independent of input source.
  function choreograph(previous, current, axis, sign, offset) {
    const style = current.dataset.transition;
    const progress = Math.abs(offset);
    const times = {push:660, 'page-flip':735, 'pixel-dissolve':780, 'warp-zoom':675, iris:720};
    const duration = Math.max(520, Math.round(times[style]-progress*168));
    main.dataset.turn = style;
    previous.classList.add('leaving');
    if (stage.classList.contains('live')) flight.surge(axis,sign,style);
    const along = (pct,z) => 'translate3d('+(axis==='x'?pct+'%':'0')+','+
      (axis==='y'?pct+'%':'0')+','+z+'px)';
    const hinge = deg => axis==='x' ? ' rotateY('+sign*deg+'deg)' : ' rotateX('+(-sign*deg)+'deg)';
    const last = {transform:'none',opacity:1};
    const dragFrom = {transform:pose(axis,offset),opacity:1-.32*progress};
    const dragTo = {transform:pose(axis,sign+offset,true),opacity:Math.min(1,.45+progress)};
    let enter, leave, easing = spring;
    switch (style) {
      case 'page-flip': {
        const edge = sign*50;
        const fold = along(-edge,0)+hinge(90)+along(edge,0);
        // A page is opaque until seen edge-on. Fading it would double-print
        // the two headlines where the sheets overlap.
        leave = [dragFrom,{transform:fold,opacity:1}];
        enter = [offset ? dragTo : {transform:along(sign*5,-180)+hinge(-7)+' scale(.96)',opacity:.58},last];
        break;
      }
      case 'pixel-dissolve':
        easing = 'linear';
        leave = [dragFrom,{transform:along(-sign*(4+progress*100),-80)+' scale(.96)',opacity:0,offset:.43},
          {transform:'none',opacity:0}];
        enter = [offset ? dragTo : {transform:along(sign*5,-75)+' scale(.96)',opacity:0},
          {transform:along(sign*(1-progress)*3,-42)+' scale(.97)',opacity:offset ? .56 : .05,offset:.32,easing:spring},last];
        startWipe(style,axis,sign,duration);
        break;
      case 'warp-zoom':
        leave = [dragFrom,{transform:along(-sign*(4+progress*100),180)+' scale(1.14)',opacity:0,offset:.64},
          {transform:'scale(1.14)',opacity:0}];
        enter = [offset ? dragTo : {transform:along(sign*6,-295)+' scale(.86)',opacity:.08},last];
        break;
      case 'iris':
        easing = 'linear';
        leave = [dragFrom,{transform:along(offset*100,-110)+' scale(.95)',opacity:1,offset:.29},
          {transform:along(offset*100,-120)+' scale(.94)',opacity:0,offset:.39},
          {transform:'none',opacity:0}];
        enter = [offset ? dragTo : {transform:'scale(1.13)',opacity:0},
          {transform:'scale(1.09)',opacity:offset ? 1 : 0,offset:.3},
          {transform:'scale(1.08)',opacity:1,offset:.39,easing:spring},last];
        startWipe(style,axis,sign,duration);
        break;
      default:
        leave = [dragFrom,{transform:pose(axis,-sign*Math.max(.72,progress+.16)),opacity:0}];
        enter = [offset ? dragTo : {transform:pose(axis,sign*.56,true),opacity:.34},last];
    }
    const outgoing = exitMotion = previous.animate(leave,{duration,easing});
    const incoming = enterMotion = current.animate(enter,{duration,easing});
    outgoing.id = style+'-exit';
    incoming.id = style+'-enter';
    outgoing.onfinish = () => {
      if (exitMotion === outgoing) previous.classList.remove('leaving');
    };
    incoming.onfinish = () => {
      if (enterMotion !== incoming) return;
      delete main.dataset.turn;
      clearOverlay();
      if (current.classList.contains('reader-page')) syncStage();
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
    slides[n].scrollIntoView({behavior: smooth && !reduced.matches ? 'smooth' : 'instant', block: 'start'});
    highlightMonth();
  }
  function mode(isStory, n = index) {
    observer?.disconnect();
    preflight?.disconnect();
    active.clear();
    resetMotion();
    wheelGesture = null;
    story = isStory;
    index = n;
    root.classList.toggle('story-mode', story);
    root.classList.toggle('scroll-mode', !story);
    $('#story').setAttribute('aria-pressed',String(story));
    $('#scroll').setAttribute('aria-pressed',String(!story));
    slides.forEach((slide,i) => {
      slide.classList.toggle('current',story && n === i);
      slide.inert = story && n !== i;
      pause(slide);
    });
    sizeArt();
    if (story) {
      window.scrollTo(0,0);
      reveal(slides[n]);
      setPager();
    } else {
      moveTo(n,false);
      observe();
    }
    syncStage();
  }
  function clearDrag() {
    if (!drag) return;
    cancelAnimationFrame(dragFrame);
    dragFrame = 0;
    const {slide,peek,pointer} = drag;
    drag = null;
    main.classList.remove('dragging');
    if (main.hasPointerCapture(pointer)) main.releasePointerCapture(pointer);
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
    const adjacent = direction ? slides[index+direction] : null;
    if (drag.peek !== adjacent) {
      if (drag.peek) {
        drag.peek.classList.remove('peeking');
        drag.peek.style.removeProperty('transform');
        drag.peek.style.removeProperty('opacity');
      }
      drag.peek = adjacent;
      if (adjacent) {
        adjacent.classList.add('peeking');
        fitText([adjacent]);
      }
    }
    const fraction = distance/size;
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
    const {axis,offset,velocity,distance,size,slide,lastTime} = drag;
    const next = index-Math.sign(distance);
    const quick = Math.abs(distance) > 13 && Math.sign(velocity) === Math.sign(distance)
      && Math.abs(velocity) > .48 && e && e.timeStamp-lastTime < 100;
    const commit = !cancelled && (Math.abs(distance) > Math.min(110,size*.16) || quick);
    clearDrag();
    if (commit && turn(next,axis,offset)) {
      learnedSwipe();
    } else if (!reduced.matches && offset) {
      snapMotion = slide.animate([{transform:pose(axis,offset)}, {transform:'none'}],{duration:380,easing:spring});
    }
  }
  function moveDrag(e) {
    if (!drag || drag.pointer !== e.pointerId) return;
    const x = e.clientX-drag.x, y = e.clientY-drag.y;
    if (!drag.axis) {
      if (Math.hypot(x,y) < 6) return;
      resetDragAnimations();
      drag.axis = Math.abs(x) > Math.abs(y) ? 'x' : 'y';
      drag.size = drag.axis === 'x' ? main.clientWidth : main.clientHeight;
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
    clearOverlay();
    delete main.dataset.turn;
    snapMotion?.cancel();
    enterMotion?.cancel();
    exitMotion?.cancel();
    enterMotion = exitMotion = null;
    document.querySelectorAll('.leaving').forEach(el=>el.classList.remove('leaving'));
    if (stage.classList.contains('print-edge')) syncStage();
  }
  main.addEventListener('pointerdown',e=>{
    if (!story || theater.open || e.button !== 0) return;
    if (!e.isPrimary) { finishDrag(null,true); return; }
    if (e.target.closest('button, a, input, textarea, select, [contenteditable], [role=button]')) return;
    clearDrag();
    drag = {pointer:e.pointerId,x:e.clientX,y:e.clientY,lastTime:e.timeStamp,
      slide:slides[index],distance:0,velocity:0,axis:'',offset:0,peek:null};
    main.setPointerCapture(e.pointerId);
  });
  main.addEventListener('pointermove',moveDrag);
  main.addEventListener('pointerup',e=>finishDrag(e));
  for (const type of ['pointercancel','lostpointercapture']) main.addEventListener(type,e=>finishDrag(e,true));
  addEventListener('blur',()=>finishDrag(null,true));

  // Latch one decision for an entire trackpad burst, including its decaying
  // inertial tail. Ignore ctrl+wheel (pinch zoom). Panorama scrolls natively.
  addEventListener('wheel',e=>{
    preferred = -1;
    if (!story || theater.open || e.ctrlKey || e.metaKey || drag) return;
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
    if (turn(index+Math.sign(gesture.sum),gesture.axis)) learnedSwipe();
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
    if (!theater.open) theater.showModal();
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
    button.onclick = () => {
      const to = slides.findIndex(s => s.id === button.dataset.to);
      if (theater.open) dismiss(true,to);
      else moveTo(to,true);
    };
  });
  document.querySelectorAll('[data-theme]').forEach(b => b.onclick = () => {
    pickTheme(b.dataset.theme);
    if (flight && stage.classList.contains('live')) flight.focus($('#finale'));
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
    if (!reduced.matches) slide.querySelector('article').animate(
      [{opacity:.45,transform:'perspective(1200px) rotateX(-12deg) translateZ(-45px)'},{opacity:1,transform:'none'}],
      {duration:450,easing:spring});
  }
  main.addEventListener('click',event => {
    const button = event.target.closest('[data-lang],.issue-toggle');
    if (!button) return;
    if (button.classList.contains('issue-toggle')) readEdition(button.closest('.slide'));
    else {
      setLanguage(button.dataset.lang);
      sizeArt();
    }
    if (story) setPager();
  });
  addEventListener('keydown', event => {
    if (event.key === 'Escape' && !theater.open) {
      const issue = (story ? slides[index] : event.target.closest('.slide'));
      if (issue?.matches('.reader-page[data-poster-label]')) return readEdition(issue);
    }
    if (theater.open || !story || event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.key === 'Escape') return mode(false);
    if (event.code === 'Space' && event.target.closest('button:focus-visible')) return;
    const delta = ['ArrowRight','ArrowDown',' '].includes(event.key) ? 1
      : ['ArrowUp','ArrowLeft'].includes(event.key) ? -1 : 0;
    if (delta) { event.preventDefault(); turn(index+delta,['ArrowDown','ArrowUp'].includes(event.key)?'y':'x'); }
  });
  for (const event of ['pointerdown','touchstart','keydown']) {
    addEventListener(event, () => { preferred = -1; }, {passive:true});
  }
  slides.forEach(slide => {
    slide.querySelectorAll('.rise').forEach((el, i) => el.style.setProperty('--order', Math.min(i,9)));
  });
  root.classList.add('interactive');
  if (params.get('skipIntro') === '1') mode(false);
  else playIntro();
  function syncPlayback() {
    for (const slide of slides) syncVideos(slide,slide.classList.contains('onstage') && !theater.open);
    syncVideos(theater,theater.open);
    syncStage();
  }
  document.addEventListener('visibilitychange',syncPlayback);
  reduced.addEventListener('change', () => {
    if (reduced.matches) {
      resetMotion();
      curtainMotion?.finish();
      document.getAnimations().forEach(a=>a.cancel());
      slides.forEach(s=>{ s.classList.remove('entering'); settleNumbers(s); });
      if (theater.open) ready();
    }
    if (story) setPager();
    syncPlayback();
  });
})();
