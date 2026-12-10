/**
 * Pepper - David's dog, living in a glass habitat in the corner of drose.io.
 *
 * Ground-up Nano Banana 3 redesign:
 *   - Skeleton-guided 2.5D illustrated sprites (40 retina frames across 8 states,
 *     native RGBA alpha transparency, 0px drift) rendered on a HiDPI canvas.
 *   - Pass-2 live-swappable accessory layers (hard hat, research glasses,
 *     courier bandana, wax-sealed letter, bone treat, mini hammer) locked to
 *     per-frame skeleton anchor coordinates.
 *   - High-craft illustrated collaborative dog house diorama (180x108 canvas)
 *     plus time-of-day glass atmosphere and interactive treat toss.
 *   - Agentic chat panel with live SSE tool traces, emote-driven body language,
 *     rich link cards, and homepage section spotlighting.
 *
 * Energy-disciplined: locks looping motion to window.Energy (active/calm/still)
 * and the 1/12 s ambient clock; sits still under prefers-reduced-motion.
 */

(function () {
  'use strict';

  // ============================================================
  // Constants & Sprite Configuration (v3 Nano Banana 3 Atlas)
  // ============================================================

  const SHEET_URL = '/assets/images/pepper_spritesheet_v3.webp?v=1';
  const ACC_URL = '/assets/images/pepper_accessories_v3.webp?v=1';
  const META_URL = '/assets/images/pepper_spritesheet_v3.json?v=1';
  const FRAME_W = 160;
  const FRAME_H = 144;

  // Frame cadence per state (counts and row y synced from META_URL; defaults match v3 atlas)
  const ANIM = {
    idle:  { y: 0,    n: 4, ms: 440 },
    walk:  { y: 144,  n: 8, ms: 105 },
    run:   { y: 288,  n: 8, ms: 68  },
    sit:   { y: 432,  n: 4, ms: 680 },
    nap:   { y: 576,  n: 4, ms: 960 },
    happy: { y: 720,  n: 4, ms: 135 },
    alert: { y: 864,  n: 4, ms: 380 },
    work:  { y: 1008, n: 4, ms: 175 },
  };

  // Day-lines API uses 'lie' for napping; map cleanly.
  const DAY_KEY = { nap: 'lie' };

  const STATUS = {
    idle: 'hanging out',
    walk: 'sniffing around',
    sit: 'sitting pretty',
    nap: 'napping',
    happy: 'say hi',
    alert: 'watching you',
    work: 'hammering away',
    listening: 'listening',
    thinking: 'thinking…',
    running: 'running it to david…',
    delivered: 'delivered',
    letter: 'has a letter for you',
    treat: 'chomp! good treat',
  };

  // Calibrated Pass-2 accessory anchor tweaks (verified in live browser screenshots)
  const GEAR_SPEC = {
    hardhat: { anchor: 'head',  size: 44, ox: 0,  oy: -7, rotFactor: 0.55 },
    glasses: { anchor: 'eyes',  size: 35, ox: -1, oy: -4, rotFactor: 0.45 },
    bandana: { anchor: 'neck',  size: 40, ox: 2,  oy: 6,  rotFactor: 0.25 },
    letter:  { anchor: 'mouth', size: 32, ox: 4,  oy: 4,  rotFactor: 0.3  },
    bone:    { anchor: 'mouth', size: 30, ox: 3,  oy: 3,  rotFactor: 0.25 },
    hammer:  { anchor: 'mouth', size: 34, ox: 12, oy: 12, rotFactor: 0.6  },
  };

  const WARDROBE_CYCLE = ['auto', 'hardhat', 'glasses', 'bandana'];
  const WARDROBE_LABEL = {
    auto: 'gear · auto',
    hardhat: 'gear · hard hat',
    glasses: 'gear · specs',
    bandana: 'gear · bandana',
  };

  const GREETING = "hi! i'm pepper, david's dog. ask me about his posts or projects, or tell me something and i'll carry it to him *tilt*";
  const FALLBACK = '*whimper* something went wrong on my end. try again in a moment?';
  const MAX_LEN = 1000;

  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const TAP = window.matchMedia('(pointer: coarse)').matches ? 'tap' : 'click';
  const ua = navigator.userAgent || '';
  const IN_APP = /FBAN|FBAV|Instagram|LinkedInApp|Twitter|Line\/|MicroMessenger/i.test(ua) ||
    (/iPhone|iPad|iPod/.test(ua) && /AppleWebKit/.test(ua) && !/Safari/.test(ua));

  const chat = {
    open: false,
    loaded: false,
    sending: false,
    contactEmail: null,
    telegramLink: null,
    relayed: false,
    askedContact: false,
    unread: false,
    es: null,
    chips: null,
    lastDavidTs: null,
    historyPromise: null,
  };

  let vid = null;
  let root, home, statusEl, dotEl, stage, petEl, spriteCanvas, spriteCtx, shadowEl, bubble;
  let panel, log, form, input, sendBtn, lastFocus, treatBtn, gearBtn, gearPanelBtn, treatEl;

  // Sprite assets
  let spriteImg = null;
  let accImg = null;
  let spriteMeta = null;
  let lastDrawKey = '';

  // ============================================================
  // Visitor id ('__vid', shared with the server's visitor memory)
  // ============================================================

  function getCookie(name) {
    const m = document.cookie.match(new RegExp('(^| )' + name + '=([^;]+)'));
    return m ? decodeURIComponent(m[2]) : null;
  }

  function uuid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
      const r = Math.random() * 16 | 0;
      return (c === 'x' ? r : (r & 0x3 | 0x8)).toString(16);
    });
  }

  function visitorId() {
    if (vid) return vid;
    try { vid = localStorage.getItem('__vid'); } catch { /* storage blocked */ }
    if (!vid) vid = getCookie('__vid');
    if (!vid) vid = uuid();
    try { localStorage.setItem('__vid', vid); } catch { /* storage blocked */ }
    if (!getCookie('__vid')) {
      document.cookie = '__vid=' + encodeURIComponent(vid) + '; expires=' +
        new Date(Date.now() + 3650 * 864e5).toUTCString() + '; path=/; SameSite=Lax' +
        (location.protocol === 'https:' ? '; Secure' : '');
    }
    return vid;
  }

  // ============================================================
  // DOM helpers
  // ============================================================

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  const ENVELOPE = '<svg width="18" height="12" viewBox="0 0 22 15" aria-hidden="true"><rect x="1" y="1" width="20" height="13" rx="2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M1.5 1.8 11 8.5l9.5-6.7" stroke="currentColor" stroke-width="1.6" fill="none"/></svg>';
  const ARROW = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M2 8h11M9 4l4 4-4 4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  const TG = '<svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true"><path d="M14.5 2 1.8 7c-.6.2-.6.8 0 1l3.1 1 1.2 3.7c.2.5.6.5.9.2l1.8-1.6 3.3 2.4c.5.3.9.1 1-.4L15.3 2.7c.1-.6-.3-.9-.8-.7Z" fill="currentColor"/></svg>';
  const BONE_SVG = '<svg width="13" height="13" viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M5.4 7.2a2.2 2.2 0 1 1 1.8-3.4l.4.5 4.8 4.8.5.4a2.2 2.2 0 1 1-1.3 3.9 2.2 2.2 0 1 1-2.6 1.2l-.4-.5-4.8-4.8-.5-.4a2.2 2.2 0 0 1 2.1-1.7Z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  const GEAR_SVG = '<svg width="13" height="13" viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M4 13.5c0-3.3 2.7-6 6-6s6 2.7 6 6H4Z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M2.5 13.5h15M10 7.5V5.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';

  const LINK_RE = /(https?:\/\/[^\s<>"']+)|(^|\s)(\/[a-z0-9][\w\-./#?=&%]*)/gi;

  function appendRich(parent, text, allowActions) {
    text = String(text);
    let last = 0;
    let m;
    LINK_RE.lastIndex = 0;
    while ((m = LINK_RE.exec(text)) !== null) {
      const lead = m[2] || '';
      const start = m.index + lead.length;
      let url = m[1] || m[3];
      if (start > last) appendActions(parent, text.slice(last, start), allowActions);
      let trail = '';
      while (/[.,!?;:)\]]$/.test(url)) { trail = url.slice(-1) + trail; url = url.slice(0, -1); }
      const a = el('a', null, url);
      a.href = url;
      if (/^https?:/i.test(url) && url.indexOf(location.origin) !== 0) {
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
      }
      parent.appendChild(a);
      if (trail) parent.appendChild(document.createTextNode(trail));
      last = m.index + m[0].length;
    }
    if (last < text.length) appendActions(parent, text.slice(last), allowActions);
  }

  function appendActions(parent, chunk, allowActions) {
    if (!allowActions) { parent.appendChild(document.createTextNode(chunk)); return; }
    chunk.split(/(\*[^*\n]{1,60}\*)/g).forEach(function (p) {
      if (!p) return;
      if (/^\*[^*\n]{1,60}\*$/.test(p)) parent.appendChild(el('em', null, p));
      else parent.appendChild(document.createTextNode(p));
    });
  }

  // ============================================================
  // Home: the glass habitat & canvas-composited Nano Banana 3 pet
  // ============================================================

  const pet = {
    mode: 'sit',
    x: 0,
    targetX: 0,
    facing: -1,           // -1 = looking left, toward the page
    frame: 0,
    frameAt: 0,
    nextThink: 0,
    carrying: false,
    holdingBone: false,
    away: false,
    busy: null,           // 'listening' | 'thinking' | 'running' | 'letter' | 'delivered' | 'working' | 'treat'
    toolGear: null,       // 'glasses' | 'hardhat' | null during agentic tool calls
    wardrobe: 'auto',     // 'auto' | 'hardhat' | 'glasses' | 'bandana'
    emoteUntil: 0,
    lastPoke: 0,
    width: 0,
    displayW: 84,
    displayH: 76,
    line: null,
    traceLabel: null,
  };

  try {
    const savedGear = localStorage.getItem('__pepper_gear');
    if (savedGear && WARDROBE_CYCLE.indexOf(savedGear) >= 0) pet.wardrobe = savedGear;
  } catch { /* storage blocked */ }

  function css(node, prop, value) {
    if (!node) return;
    const memo = node._css || (node._css = {});
    if (memo[prop] === value) return;
    memo[prop] = value;
    node.style[prop] = value;
  }

  function timeOfDayBucket() {
    const h = new Date().getHours();
    if (h < 6 || h >= 21) return 'night';
    if (h < 9) return 'dawn';
    if (h < 17) return 'day';
    return 'dusk';
  }

  function activeGearList() {
    // Sleeping dog takes off hat & glasses to stay cozy
    if (pet.mode === 'nap') return [];
    const list = [];
    if (pet.wardrobe !== 'auto') {
      list.push(pet.wardrobe);
    } else {
      if (pet.busy === 'working' || pet.mode === 'work') list.push('hardhat');
      if (pet.toolGear === 'glasses' || pet.busy === 'thinking') list.push('glasses');
      else if (pet.toolGear === 'hardhat' && list.indexOf('hardhat') < 0) list.push('hardhat');
      if (pet.carrying) list.push('bandana');
    }
    if (pet.carrying) list.push('letter');
    else if (pet.holdingBone) list.push('bone');
    else if (pet.mode === 'work' && (pet.busy === 'working' || pet.wardrobe === 'hardhat')) list.push('hammer');
    return list;
  }

  function drawPepperCanvas(force) {
    if (!spriteCtx || !spriteImg) return;
    const animName = ANIM[pet.mode] ? pet.mode : 'sit';
    const a = ANIM[animName];
    const fi = pet.frame % a.n;
    const gear = activeGearList();
    const drawKey = animName + ':' + fi + ':' + pet.facing + ':' + gear.join(',');
    if (!force && drawKey === lastDrawKey) return;
    lastDrawKey = drawKey;

    spriteCtx.clearRect(0, 0, FRAME_W, FRAME_H);
    spriteCtx.save();
    if (pet.facing < 0) {
      spriteCtx.translate(FRAME_W, 0);
      spriteCtx.scale(-1, 1);
    }

    // Pass 1: Nano Banana 3 skeleton-guided base sprite frame
    const metaAnim = spriteMeta && spriteMeta.animations && spriteMeta.animations[animName];
    const metaFrame = metaAnim && metaAnim.frames && metaAnim.frames[fi];
    const sx = metaFrame ? metaFrame.x : fi * FRAME_W;
    const sy = metaFrame ? metaFrame.y : a.y;
    spriteCtx.drawImage(spriteImg, sx, sy, FRAME_W, FRAME_H, 0, 0, FRAME_W, FRAME_H);

    // Pass 2: Live-swappable Nano Banana 3 accessory overlays anchored to skeleton joints
    if (accImg && spriteMeta && spriteMeta.accessories && metaFrame && gear.length) {
      const items = spriteMeta.accessories.items || {};
      // Draw bandana first (neck), then glasses, hardhat, and mouth/paw props on top
      const order = ['bandana', 'glasses', 'hardhat', 'letter', 'bone', 'hammer'];
      order.forEach(function (gname) {
        if (gear.indexOf(gname) < 0) return;
        const item = items[gname];
        const spec = GEAR_SPEC[gname];
        if (!item || !spec) return;
        const pt = metaFrame[spec.anchor];
        if (!pt) return;
        let ox = spec.ox;
        let oy = spec.oy;
        let rot = ((metaFrame.rot || 0) * spec.rotFactor) * Math.PI / 180;
        // Swing the hammer cleanly with his paw frames during work!
        if (gname === 'hammer') {
          const swing = [-28, -8, 18, 4][fi % 4];
          rot = swing * Math.PI / 180;
          oy += [-6, -2, 6, 3][fi % 4];
        }
        spriteCtx.save();
        spriteCtx.translate(pt[0] + ox, pt[1] + oy);
        if (rot) spriteCtx.rotate(rot);
        spriteCtx.drawImage(
          accImg,
          item.x, item.y, item.size, item.size,
          -spec.size / 2, -spec.size / 2, spec.size, spec.size
        );
        spriteCtx.restore();
      });
    }

    spriteCtx.restore();
  }

  function loadSpriteAssets() {
    fetch(META_URL)
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (m) {
        if (!m || !m.animations) return;
        spriteMeta = m;
        Object.keys(ANIM).forEach(function (k) {
          if (m.animations[k]) {
            ANIM[k].y = m.animations[k].y;
            ANIM[k].n = m.animations[k].n;
          }
        });
        drawPepperCanvas(true);
      })
      .catch(function () { /* fallback constants work */ });

    const sImg = new Image();
    sImg.decoding = 'async';
    sImg.onload = function () { spriteImg = sImg; drawPepperCanvas(true); };
    sImg.src = SHEET_URL;

    const aImg = new Image();
    aImg.decoding = 'async';
    aImg.onload = function () { accImg = aImg; drawPepperCanvas(true); };
    aImg.src = ACC_URL;
  }

  function measure() {
    const small = window.matchMedia('(max-width: 520px)').matches;
    pet.displayW = small ? 72 : 86;
    pet.displayH = Math.round(pet.displayW * (FRAME_H / FRAME_W));
    css(spriteCanvas, 'width', pet.displayW + 'px');
    css(spriteCanvas, 'height', pet.displayH + 'px');
    pet.width = stage.clientWidth;
    const m = maxX();
    if (!pet.away) {
      pet.x = Math.min(pet.x, m);
      pet.targetX = Math.min(pet.targetX, m);
    }
    render();
  }

  function maxX() { return Math.max(0, pet.width - pet.displayW); }

  let dayLines = null;
  function lineFor(mode) {
    const dk = DAY_KEY[mode] || mode;
    const list = dayLines && dayLines[dk];
    return list && list.length ? list[Math.floor(Math.random() * list.length)] : STATUS[mode];
  }

  function setMode(mode) {
    if (mode === 'lie') mode = 'nap';
    if (!ANIM[mode]) mode = 'sit';
    if (pet.mode === mode) return;
    pet.mode = mode;
    pet.line = lineFor(mode);
    pet.frame = 0;
    pet.frameAt = performance.now();
    root.dataset.mode = mode;
    updateStatus();
    render();
    schedule();
  }

  function updateStatus() {
    if (pet.traceLabel) { statusEl.textContent = pet.traceLabel; return; }
    const key = pet.busy || (home.matches(':hover') && !chat.open ? 'happy' : pet.mode);
    statusEl.textContent = key === 'working' ? workStatus() : (key === pet.mode && pet.line) || STATUS[key] || '';
  }

  function render() {
    drawPepperCanvas(false);
    const dpr = window.devicePixelRatio || 1;
    const px = function (v) { return Math.round(v * dpr) / dpr + 'px'; };
    css(petEl, 'transform', 'translateX(' + px(pet.x) + ')');
    if (petEl.classList.contains('left') !== (pet.facing < 0)) petEl.classList.toggle('left', pet.facing < 0);
    css(shadowEl, 'transform', 'translateX(' + px(pet.x + pet.displayW * 0.5) + ')');
    css(shadowEl, 'opacity', pet.away ? '0' : '');
  }

  function walkTo(x, run) {
    pet.targetX = Math.max(0, Math.min(maxX(), x));
    if (Math.abs(pet.targetX - pet.x) < 2) return false;
    pet.facing = pet.targetX > pet.x ? 1 : -1;
    setMode(run ? 'run' : 'walk');
    return true;
  }

  // Trigger a temporary expressive emote from Pepper's chat brain!
  function playEmote(emote) {
    if (!emote || reduced || pet.busy === 'running') return;
    const now = performance.now();
    pet.emoteUntil = now + 2600;
    if (emote === 'happy' || emote === 'excited' || emote === 'proud') {
      setMode('happy');
      emitPetParticle(emote === 'excited' ? '✦' : '♥');
    } else if (emote === 'curious' || emote === 'thinking') {
      setMode('alert');
    } else if (emote === 'working') {
      setMode('work');
    } else if (emote === 'sleepy') {
      setMode('nap');
    } else {
      setMode('idle');
    }
    setTimeout(function () {
      if (performance.now() >= pet.emoteUntil - 40 && !pet.busy && pet.mode !== 'walk' && pet.mode !== 'run') {
        setMode(chat.open ? 'sit' : 'idle');
      }
    }, 2650);
  }

  function emitPetParticle(sym) {
    if (!stage || reduced) return;
    const p = el('i', 'ph-burst', sym || '✦');
    p.style.left = Math.round(pet.x + pet.displayW * 0.5 + (Math.random() - 0.5) * 24) + 'px';
    stage.appendChild(p);
    setTimeout(function () { p.remove(); }, 950);
  }

  // Interactive treat toss!
  let treatActive = false;
  function tossTreat() {
    if (treatActive || pet.away || pet.busy === 'running') return;
    poke();
    const landingX = Math.max(44, Math.min(maxX() - 12, (pet.x > maxX() * 0.5 ? maxX() * 0.28 : maxX() * 0.78)));
    if (reduced) {
      pet.busy = 'treat';
      pet.holdingBone = true;
      updateStatus();
      drawPepperCanvas(true);
      setTimeout(function () { pet.holdingBone = false; if (pet.busy === 'treat') pet.busy = chat.open ? 'listening' : null; updateStatus(); drawPepperCanvas(true); }, 2400);
      return;
    }
    treatActive = true;
    if (treatEl) treatEl.remove();
    treatEl = el('span', 'ph-treat');
    treatEl.style.left = Math.round(landingX + pet.displayW * 0.45) + 'px';
    stage.appendChild(treatEl);
    pet.busy = 'treat';
    updateStatus();
    setTimeout(function () {
      if (!walkTo(landingX, true)) catchTreat();
    }, 220);
  }

  function catchTreat() {
    if (treatEl) { treatEl.remove(); treatEl = null; }
    treatActive = false;
    pet.holdingBone = true;
    setMode('happy');
    emitPetParticle('♥');
    setTimeout(function () { emitPetParticle('✦'); }, 220);
    drawPepperCanvas(true);
    setTimeout(function () {
      pet.holdingBone = false;
      if (pet.busy === 'treat') pet.busy = chat.open ? 'listening' : null;
      if (pet.mode === 'happy') setMode(chat.open ? 'sit' : 'idle');
      updateStatus();
      drawPepperCanvas(true);
    }, 2200);
  }

  function cycleWardrobe() {
    const idx = (WARDROBE_CYCLE.indexOf(pet.wardrobe) + 1) % WARDROBE_CYCLE.length;
    setGear(WARDROBE_CYCLE[idx]);
  }

  function setGear(mode) {
    if (WARDROBE_CYCLE.indexOf(mode) < 0) mode = 'auto';
    pet.wardrobe = mode;
    try { localStorage.setItem('__pepper_gear', mode); } catch { /* ignore */ }
    const label = WARDROBE_LABEL[mode];
    if (gearBtn) {
      gearBtn.title = label;
      gearBtn.setAttribute('aria-label', label);
      gearBtn.classList.toggle('is-active', mode !== 'auto');
    }
    if (gearPanelBtn) {
      gearPanelBtn.textContent = label;
      gearPanelBtn.classList.toggle('is-active', mode !== 'auto');
    }
    if (pet.mode === 'nap' && mode !== 'auto') setMode('sit');
    drawPepperCanvas(true);
    emitPetParticle('✦');
  }

  // Calm autonomous brain when idle
  function think(now) {
    pet.nextThink = now + 3200 + Math.random() * 4400;
    if (pet.away || pet.busy === 'running' || pet.busy === 'working' || treatActive) return;
    if (now < pet.emoteUntil) return;

    if (chat.open) {
      if (pet.mode === 'walk' || pet.mode === 'run') return;
      pet.facing = -1;
      setMode(Math.random() < 0.78 ? 'sit' : 'idle');
      return;
    }
    if (pet.busy === 'letter') { pet.facing = -1; setMode('sit'); return; }

    if (energy !== 'active') {
      if (pet.mode !== 'nap' && pet.mode !== 'sit') setMode(Math.random() < 0.55 ? 'nap' : 'sit');
      return;
    }

    const hour = new Date().getHours();
    const drowsy = (hour >= 0 && hour < 6) || now - pet.lastPoke > 75000;
    if (drowsy && Math.random() < 0.6) { setMode('nap'); return; }
    if (pet.mode === 'nap' && Math.random() < 0.7) return;

    const r = Math.random();
    if (r < 0.48) {
      const span = maxX();
      const hop = (span * 0.24) + Math.random() * span * 0.5;
      if (!walkTo(pet.x + (Math.random() < 0.5 ? -hop : hop))) setMode('idle');
    } else if (r < 0.72) {
      setMode('sit');
    } else if (r < 0.88) {
      setMode('idle');
    } else {
      pet.facing = -pet.facing;
      setMode('idle');
      render();
    }
  }

  function arrive() {
    if (treatActive) { catchTreat(); return; }
    if (pet.busy === 'running' && pet.carrying) {
      pet.away = true;
      render();
      setTimeout(function () {
        pet.carrying = false;
        pet.away = false;
        pet.busy = 'delivered';
        pet.x = pet.width + 4;
        updateStatus();
        drawPepperCanvas(true);
        walkTo(maxX() * 0.62, true);
        setTimeout(function () { if (pet.busy === 'delivered') { pet.busy = null; updateStatus(); } }, 4000);
      }, 1400);
      return;
    }
    if (chat.open) { pet.facing = -1; setMode('sit'); return; }
    if (pet.busy === 'letter') { pet.facing = -1; setMode('sit'); return; }
    setMode(Math.random() < 0.6 ? 'sit' : 'idle');
  }

  // Energy-aware scheduler aligned to the 1/12 s ambient clock
  let energy = 'active';
  let loopTimer = 0, loopRaf = 0, lastTick = 0, houseAt = 0;
  const WALK_SPEED = 32, RUN_SPEED = 178; // px/s
  const moving = function () { return pet.mode === 'walk' || pet.mode === 'run'; };

  function schedule() {
    if (!stage || reduced) return;
    clearTimeout(loopTimer); loopTimer = 0;
    if (pet.mode === 'run') {
      if (!loopRaf) loopRaf = requestAnimationFrame(function (t) { loopRaf = 0; step(t); });
      return;
    }
    if (loopRaf) { cancelAnimationFrame(loopRaf); loopRaf = 0; }
    if (energy === 'still' && !moving()) return;

    const now = performance.now();
    const a = ANIM[pet.mode] || ANIM.sit;
    const walking = pet.mode === 'walk';
    let due = walking ? now + 1000 / WALK_SPEED : pet.nextThink;
    if (a.n > 1) due = Math.min(due, pet.frameAt + a.ms);
    if (houseAnimates && energy === 'active') due = Math.min(due, houseAt + 120);

    const phase = ambientPhase();
    if (phase >= 0) {
      const tl = document.timeline.currentTime;
      const last = tl - phase;
      const grid = walking ? TICK / 2 : TICK;
      const at = walking ? last + Math.ceil((tl + 1 - last) / grid) * grid
        : last + Math.ceil((due - now + tl - last) / grid) * grid;
      loopTimer = setTimeout(function () { loopTimer = 0; onFrameAt(at); }, Math.max(0, at - tl - 12));
      return;
    }
    loopTimer = setTimeout(function () { loopTimer = 0; step(performance.now()); }, Math.max(0, due - now));
  }

  const TICK = 1000 / 12;
  let ambient = null;
  function ambientPhase() {
    if (!ambient && document.getAnimations) {
      ambient = document.getAnimations().find(function (x) { return x.animationName === 'particle-drift'; }) || null;
    }
    if (!ambient || ambient.playState !== 'running' || ambient.currentTime == null) return -1;
    return ambient.currentTime % TICK;
  }
  function onFrameAt(at) {
    loopRaf = requestAnimationFrame(function (t) {
      loopRaf = 0;
      if (t < at - 1) onFrameAt(at);
      else step(t);
    });
  }

  function onEnergy(level) {
    const was = energy;
    energy = level;
    if (level === 'still' && !moving() && !pet.away && !pet.busy && !chat.open) setMode('nap');
    if (level === 'active' && was !== 'active') {
      pet.nextThink = Math.min(pet.nextThink, performance.now() + 1500);
      if (Date.now() - lastPoll > POLL_MS) poll();
    }
    if (houseAnimates && level !== 'active') drawHouse(0);
    schedule();
  }

  function step(now) {
    const dt = Math.min(0.1, (now - (lastTick || now)) / 1000);
    lastTick = now;

    if (houseAnimates && energy === 'active' && now - houseAt >= 120) { houseAt = now; drawHouse(now); }

    const a = ANIM[pet.mode] || ANIM.sit;
    if (a.n > 1 && now - pet.frameAt >= a.ms) {
      pet.frame = (pet.frame + 1) % a.n;
      pet.frameAt = now;
      drawPepperCanvas(false);
    }

    if (pet.mode === 'walk' || pet.mode === 'run') {
      const speed = pet.mode === 'run' ? RUN_SPEED : WALK_SPEED;
      const d = pet.targetX - pet.x;
      const dx = Math.sign(d) * Math.min(Math.abs(d), speed * dt);
      pet.x += dx;
      render();
      if (Math.abs(pet.targetX - pet.x) < 0.6) { pet.x = pet.targetX; arrive(); }
    } else if (now >= pet.nextThink) {
      think(now);
    }
    schedule();
  }

  function runOffWithNote() {
    pet.busy = 'running';
    pet.carrying = true;
    drawPepperCanvas(true);
    if (reduced) {
      pet.busy = 'delivered';
      pet.carrying = false;
      updateStatus();
      drawPepperCanvas(true);
      setTimeout(function () { pet.busy = null; updateStatus(); }, 4000);
      return;
    }
    pet.facing = 1;
    pet.targetX = pet.width + 24;
    setMode('run');
    updateStatus();
  }

  function arriveWithLetter() {
    pet.busy = 'letter';
    pet.carrying = true;
    updateStatus();
    drawPepperCanvas(true);
    if (reduced) { render(); return; }
    pet.away = false;
    pet.x = pet.width + 4;
    walkTo(maxX() * 0.58, true);
  }

  function letterRead() {
    if (pet.busy !== 'letter') return;
    pet.busy = chat.open ? 'listening' : null;
    pet.carrying = false;
    updateStatus();
    drawPepperCanvas(true);
    render();
  }

  function poke() {
    pet.lastPoke = performance.now();
    if (pet.mode === 'nap' && !pet.busy) setMode('idle');
  }

  let pointerRaf = 0, pointerAt = 0;
  function onPointerMove(e) {
    if (pointerRaf || e.timeStamp - pointerAt < 100) return;
    pointerAt = e.timeStamp;
    pointerRaf = requestAnimationFrame(function () {
      pointerRaf = 0;
      if (chat.open || pet.away || pet.mode === 'walk' || pet.mode === 'run' || pet.mode === 'work') return;
      const r = stage.getBoundingClientRect();
      const px = r.left + pet.x + pet.displayW / 2;
      const py = r.bottom - 34;
      const dist = Math.hypot(e.clientX - px, e.clientY - py);
      if (dist > 280) return;
      pet.lastPoke = performance.now();
      const face = e.clientX < px ? -1 : 1;
      if (face !== pet.facing) { pet.facing = face; render(); }
      if (pet.mode === 'nap' && dist < 140 && !pet.busy) setMode('alert');
      else if ((pet.mode === 'idle' || pet.mode === 'sit') && dist < 180 && !pet.busy && Math.random() < 0.03) setMode('alert');
    });
  }

  function buildHome() {
    home = el('div', 'pepper-home');
    home.setAttribute('role', 'button');
    home.tabIndex = 0;
    home.setAttribute('aria-expanded', 'false');
    home.setAttribute('aria-controls', 'pepper-panel');
    home.setAttribute('aria-label', 'Talk to Pepper, David’s dog');

    // Subtle atmospheric time-of-day sky layer
    home.appendChild(el('span', 'ph-sky'));

    const caption = el('span', 'ph-caption');
    caption.appendChild(el('b', null, 'pepper'));
    statusEl = el('span', 'ph-status', STATUS.sit);
    caption.appendChild(statusEl);
    home.appendChild(caption);

    needEl = el('button', 'ph-need');
    needEl.type = 'button';
    needEl.hidden = true;
    needEl.addEventListener('click', function (e) {
      e.stopPropagation();
      open();
      showPalette();
    });
    home.appendChild(needEl);

    const actions = el('span', 'ph-actions');
    treatBtn = el('button', 'ph-mini-btn');
    treatBtn.type = 'button';
    treatBtn.innerHTML = BONE_SVG;
    treatBtn.title = 'toss pepper a treat';
    treatBtn.setAttribute('aria-label', 'Toss Pepper a treat');
    treatBtn.addEventListener('click', function (e) { e.stopPropagation(); tossTreat(); });
    actions.appendChild(treatBtn);

    gearBtn = el('button', 'ph-mini-btn' + (pet.wardrobe !== 'auto' ? ' is-active' : ''));
    gearBtn.type = 'button';
    gearBtn.innerHTML = GEAR_SVG;
    gearBtn.title = WARDROBE_LABEL[pet.wardrobe];
    gearBtn.setAttribute('aria-label', WARDROBE_LABEL[pet.wardrobe]);
    gearBtn.addEventListener('click', function (e) { e.stopPropagation(); cycleWardrobe(); });
    actions.appendChild(gearBtn);

    const cta = el('span', 'ph-cta');
    cta.appendChild(el('span', null, 'talk'));
    cta.insertAdjacentHTML('beforeend', ARROW);
    actions.appendChild(cta);
    home.appendChild(actions);

    dotEl = el('span', 'ph-dot');
    dotEl.hidden = true;
    home.appendChild(dotEl);

    // Clickable miniature agent-fleet screen on the habitat wall
    fleetEl = el('button', 'ph-fleet');
    fleetEl.type = 'button';
    fleetEl.hidden = true;
    fleetEl.appendChild(el('span', 'ph-leds'));
    fleetEl.addEventListener('click', function (e) {
      e.stopPropagation();
      open().then(function () {
        if (!chat.sending) send("what is david's agent fleet working on right now?", 'option');
      });
    });
    home.appendChild(fleetEl);

    stage = el('span', 'ph-stage');
    stage.setAttribute('aria-hidden', 'true');
    stage.appendChild(el('span', 'ph-floor'));

    houseCanvas = el('canvas', 'ph-house');
    houseCanvas.width = HOUSE_W;
    houseCanvas.height = HOUSE_H;
    houseCanvas.style.width = HOUSE_CSS_W + 'px';
    houseCanvas.style.height = HOUSE_CSS_H + 'px';
    houseCtx = houseCanvas.getContext('2d');
    stage.appendChild(houseCanvas);

    sparksEl = el('span', 'ph-sparks');
    stage.appendChild(sparksEl);

    shadowEl = el('span', 'ph-shadow');
    stage.appendChild(shadowEl);

    petEl = el('span', 'ph-pet');
    spriteCanvas = el('canvas', 'ph-sprite');
    spriteCanvas.width = FRAME_W;
    spriteCanvas.height = FRAME_H;
    spriteCtx = spriteCanvas.getContext('2d');
    petEl.appendChild(spriteCanvas);

    const z = el('span', 'ph-z');
    z.innerHTML = '<i>z</i><i>z</i><i>z</i>';
    petEl.appendChild(z);
    stage.appendChild(petEl);
    home.appendChild(stage);

    home.addEventListener('click', function () {
      chat.open ? close() : open();
    });
    home.addEventListener('keydown', function (e) {
      if (e.target !== home) return;
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); chat.open ? close() : open(); }
    });
    home.addEventListener('mouseenter', function () {
      poke();
      if (!chat.open && !pet.busy && pet.mode !== 'walk' && pet.mode !== 'run' && pet.mode !== 'work') setMode('happy');
      updateStatus();
    });
    home.addEventListener('mouseleave', function () {
      if (pet.mode === 'happy' && performance.now() > pet.emoteUntil) setMode('sit');
      updateStatus();
    });
  }

  // ============================================================
  // Illustrated Collaborative Dog House Diorama (world.ts)
  // ============================================================

  // Crisp 3x HiDPI miniature canvas (180x108 internal -> 120x72 CSS px)
  const HOUSE_W = 180, HOUSE_H = 108, HOUSE_CSS_W = 120, HOUSE_CSS_H = 72;
  const HEX = {
    red: '#e0524d', orange: '#ef8a3c', yellow: '#f2cf4a', green: '#58b368', teal: '#2fb5a8', blue: '#4a8fe0',
    indigo: '#6366f1', purple: '#9b6be0', pink: '#ee7fb3', white: '#e9e8f0', black: '#2b2b35', brown: '#8a5a34',
  };
  const C = {
    wood: '#b87f49', woodDark: '#6f4524', woodLight: '#d7ad76',
    brick: '#b2543e', mortar: '#663024',
    shingle: '#545b7c', shingleLight: '#737ba2',
    glass: '#8fd3ff', dark: '#10101b', ink: 'rgba(12, 12, 22, 0.72)',
    pole: '#949cb5', leaf: '#45a057',
  };
  const WORK = {
    floor: 'laying floor planks', walls: 'building the walls', roof: 'shingling the roof',
    door: 'hanging the door', window: 'cutting a window', paint: 'painting the walls',
  };
  const HOUSE_DOOR_X = 56;

  let houseCanvas, houseCtx, sparksEl, fleetEl, worldState = null, seenBuild = null;

  function shade(hex, f) {
    const n = parseInt(hex.slice(1), 16);
    const ch = function (v) { return Math.max(0, Math.min(255, Math.round(v * f))); };
    return 'rgb(' + ch(n >> 16) + ',' + ch((n >> 8) & 255) + ',' + ch(n & 255) + ')';
  }

  function roundRect(g, x, y, w, h, rad) {
    g.beginPath();
    g.moveTo(x + rad, y);
    g.lineTo(x + w - rad, y);
    g.quadraticCurveTo(x + w, y, x + w, y + rad);
    g.lineTo(x + w, y + h - rad);
    g.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
    g.lineTo(x + rad, y + h);
    g.quadraticCurveTo(x, y + h, x, y + h - rad);
    g.lineTo(x, y + rad);
    g.quadraticCurveTo(x, y, x + rad, y);
    g.closePath();
  }

  function drawHouse(t) {
    const w = worldState;
    const g = houseCtx;
    if (!g) return;
    g.clearRect(0, 0, HOUSE_W, HOUSE_H);
    if (!w) return;
    const P = w.parts;
    const frac = function (k) { return P[k] ? P[k].done / P[k].of : 0; };

    // Soft elliptical ground shadow
    g.fillStyle = 'rgba(0, 0, 0, 0.42)';
    g.beginPath();
    g.ellipse(62, 103, 56, 4.5, 0, 0, Math.PI * 2);
    g.fill();

    // Unbuilt plot stakes & tiny blueprint sign
    if (frac('floor') === 0) {
      g.strokeStyle = 'rgba(165, 180, 252, 0.45)';
      g.lineWidth = 1.5;
      g.setLineDash([4, 4]);
      g.beginPath(); g.moveTo(12, 101); g.lineTo(112, 101); g.stroke();
      g.setLineDash([]);
      g.fillStyle = C.woodDark; g.fillRect(102, 79, 4, 22);
      g.fillStyle = C.woodLight; roundRect(g, 92, 74, 24, 13, 2); g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1.2; g.stroke();
      g.fillStyle = C.woodDark; g.fillRect(96, 78, 16, 2); g.fillRect(96, 82, 11, 2);
    }

    // Floor deck (planks with beveled edge & grain seams)
    const fw = Math.round(102 * frac('floor'));
    if (fw > 0) {
      const grad = g.createLinearGradient(0, 94, 0, 103);
      grad.addColorStop(0, C.woodLight);
      grad.addColorStop(0.35, C.wood);
      grad.addColorStop(1, C.woodDark);
      g.fillStyle = grad;
      roundRect(g, 10, 94, fw, 9, 2);
      g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1.2; g.stroke();
      g.fillStyle = 'rgba(55, 30, 14, 0.45)';
      for (let x = 26; x < 10 + fw - 4; x += 18) g.fillRect(x, 95, 1.5, 7);
    }

    // Walls (wood siding or brick courses, painted when paint step completes)
    const wf = frac('walls');
    const wh = Math.round(52 * wf);
    const wallTop = 94 - wh;
    if (wh > 0) {
      const painted = w.parts.paint && w.parts.paint.done > 0 && w.wallColor;
      const base = painted ? HEX[w.wallColor] : w.wallMaterial === 'brick' ? C.brick : C.wood;
      const wGrad = g.createLinearGradient(18, wallTop, 104, 94);
      wGrad.addColorStop(0, shade(base, 1.08));
      wGrad.addColorStop(0.65, base);
      wGrad.addColorStop(1, shade(base, 0.78));
      g.fillStyle = wGrad;
      g.fillRect(18, wallTop, 86, wh);

      if (w.wallMaterial === 'brick' && !painted) {
        g.fillStyle = C.mortar;
        for (let y = 94; y >= wallTop; y -= 8) {
          g.fillRect(18, y - 1, 86, 1.4);
          const off = (((94 - y) / 8) % 2) ? 9 : 0;
          for (let x = 18 + off; x < 104; x += 18) {
            const topY = Math.max(wallTop, y - 8);
            g.fillRect(x, topY, 1.4, y - topY);
          }
        }
      } else {
        g.fillStyle = shade(base, 0.78);
        for (let y = 94 - 8; y > wallTop; y -= 8) g.fillRect(18, y, 86, 1.3);
        g.fillStyle = 'rgba(255,255,255,0.12)';
        for (let y = 94 - 7; y > wallTop + 1; y -= 8) g.fillRect(19, y, 84, 1);
      }
      // Corner trim boards & ink outline
      g.fillStyle = shade(base, 0.72);
      g.fillRect(18, wallTop, 4, wh);
      g.fillRect(100, wallTop, 4, wh);
      g.strokeStyle = C.ink; g.lineWidth = 1.4;
      g.strokeRect(18, wallTop, 86, wh);
    }

    // Scaffolding while shell is under construction
    const shellBusy = (wf > 0 && wf < 1) || (wf === 1 && frac('roof') < 1);
    if (shellBusy) {
      const top = wf < 1 ? wallTop - 8 : 30;
      g.fillStyle = C.pole;
      g.fillRect(12, top, 2.5, 102 - top);
      g.fillRect(107, top, 2.5, 102 - top);
      for (let y = top + 6; y < 94; y += 14) {
        g.fillRect(12, y, 9, 2);
        g.fillRect(101, y, 9, 2);
      }
    }

    // Arched Doorway + cozy blanket inside
    if (P.door && P.door.done) {
      const frame = w.doorColor ? HEX[w.doorColor] : C.woodDark;
      g.fillStyle = frame;
      g.beginPath();
      g.moveTo(46, 94); g.lineTo(46, 72);
      g.arc(60, 72, 14, Math.PI, 0, false);
      g.lineTo(74, 94); g.closePath();
      g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1.3; g.stroke();

      g.fillStyle = C.dark;
      g.beginPath();
      g.moveTo(50, 94); g.lineTo(50, 73);
      g.arc(60, 73, 10, Math.PI, 0, false);
      g.lineTo(70, 94); g.closePath();
      g.fill();

      const blanket = w.decor.find(function (d) { return d.item === 'blanket'; });
      if (blanket) {
        const bc = HEX[blanket.color || 'blue'];
        g.fillStyle = bc;
        roundRect(g, 50, 88, 20, 6, 3); g.fill();
        g.fillStyle = shade(bc, 1.25);
        g.fillRect(52, 89, 16, 1.5);
      }
    }

    // Window (warm golden glow when lantern is active!)
    if (P.window && P.window.done) {
      const glow = w.decor.some(function (d) { return d.item === 'lantern'; });
      if (glow) {
        const wg = g.createRadialGradient(87, 63, 2, 87, 63, 18);
        wg.addColorStop(0, 'rgba(255, 224, 130, 0.45)');
        wg.addColorStop(1, 'rgba(255, 224, 130, 0)');
        g.fillStyle = wg;
        g.fillRect(68, 45, 38, 36);
      }
      g.fillStyle = C.woodDark;
      roundRect(g, 79, 55, 17, 17, 2); g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1.2; g.stroke();
      g.fillStyle = glow ? '#ffe599' : C.glass;
      g.fillRect(81.5, 57.5, 12, 12);
      g.fillStyle = 'rgba(255,255,255,0.45)';
      g.fillRect(82.5, 58.5, 3, 4);
      g.fillStyle = C.woodDark;
      g.fillRect(86.8, 57.5, 1.6, 12);
      g.fillRect(81.5, 62.8, 12, 1.6);
    }

    // Roof (gable, dome, or flat with shingle texture & highlight)
    const rf = frac('roof');
    if (rf > 0) {
      const col = w.roofColor ? HEX[w.roofColor] : C.shingle;
      g.save();
      if (w.roofStyle === 'flat') {
        const h = Math.max(4, Math.round(12 * rf));
        const grad = g.createLinearGradient(0, 44 - h, 0, 44);
        grad.addColorStop(0, shade(col, 1.18));
        grad.addColorStop(1, shade(col, 0.78));
        g.fillStyle = grad;
        roundRect(g, 8, 44 - h, 106, h, 3); g.fill();
        g.strokeStyle = C.ink; g.lineWidth = 1.4; g.stroke();
      } else if (w.roofStyle === 'dome') {
        const h = Math.round(33 * rf);
        g.beginPath();
        g.ellipse(61, 45, 52, 33, 0, Math.PI, 0, false);
        g.closePath();
        g.clip();
        g.fillStyle = col;
        g.fillRect(8, 45 - h, 106, h + 1);
        g.strokeStyle = shade(col, 0.8); g.lineWidth = 1.5;
        for (let y = 42; y > 45 - h; y -= 6) { g.beginPath(); g.moveTo(8, y); g.lineTo(114, y); g.stroke(); }
        g.strokeStyle = C.ink; g.lineWidth = 2;
        g.beginPath(); g.ellipse(61, 45, 52, 33, 0, Math.PI, 0, false); g.stroke();
      } else {
        // Classic pitched gable roof
        const h = Math.round(33 * rf);
        g.beginPath();
        g.moveTo(7, 45);
        g.lineTo(61, 11);
        g.lineTo(115, 45);
        g.closePath();
        g.clip();
        const rGrad = g.createLinearGradient(61, 11, 61, 45);
        rGrad.addColorStop(0, shade(col, 1.2));
        rGrad.addColorStop(1, shade(col, 0.8));
        g.fillStyle = rGrad;
        g.fillRect(7, 45 - h, 108, h + 2);
        // Shingle courses
        g.strokeStyle = shade(col, 0.68); g.lineWidth = 1.2;
        for (let y = 41; y > 45 - h; y -= 6) {
          g.beginPath(); g.moveTo(7, y); g.lineTo(115, y); g.stroke();
        }
        g.strokeStyle = C.ink; g.lineWidth = 2.2;
        g.beginPath(); g.moveTo(7, 45); g.lineTo(61, 11); g.lineTo(115, 45); g.closePath(); g.stroke();
      }
      g.restore();
    }

    // Decorations
    const has = function (item) { return w.decor.filter(function (d) { return d.item === item; }); };
    const roofDone = rf === 1;

    // Flag
    has('flag').slice(0, 1).forEach(function (d) {
      const baseY = roofDone ? (w.roofStyle === 'flat' ? 32 : 13) : 78;
      const x = roofDone ? 61 : 124;
      g.fillStyle = C.pole;
      g.fillRect(x - 1, baseY - 14, 2, roofDone ? 16 : 24);
      const fc = HEX[d.color || 'red'];
      const wave = reduced ? 0 : Math.sin(t / 350) * 1.6;
      g.fillStyle = fc;
      g.beginPath();
      g.moveTo(x + 1, baseY - 14);
      g.lineTo(x + 15, baseY - 10 + wave);
      g.lineTo(x + 1, baseY - 6);
      g.closePath(); g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1; g.stroke();
    });

    // String lights draped under eaves
    if (has('lights').length && wf === 1) {
      const colors = [HEX.yellow, HEX.pink, HEX.teal, '#a5b4fc'];
      g.strokeStyle = 'rgba(200, 210, 240, 0.35)'; g.lineWidth = 1;
      g.beginPath(); g.moveTo(14, 46); g.quadraticCurveTo(61, 52, 108, 46); g.stroke();
      for (let i = 0, x = 18; x <= 104; x += 10, i++) {
        const y = 47 + Math.sin((x - 14) / 94 * Math.PI) * 3.5;
        const on = reduced || Math.floor(t / 480 + i) % 3 !== 0;
        const lc = colors[i % colors.length];
        if (on) {
          g.fillStyle = lc;
          g.globalAlpha = 0.25;
          g.beginPath(); g.arc(x, y, 4.5, 0, Math.PI * 2); g.fill();
          g.globalAlpha = 1;
        }
        g.fillStyle = on ? lc : 'rgba(255,255,255,0.18)';
        g.beginPath(); g.arc(x, y, 2, 0, Math.PI * 2); g.fill();
      }
    }

    // Hanging lantern with warm volumetric halo
    if (has('lantern').length) {
      const pulse = reduced ? 0.28 : 0.22 + 0.08 * Math.sin(t / 320);
      const lg = g.createRadialGradient(35, 69, 2, 35, 69, 17);
      lg.addColorStop(0, 'rgba(255, 218, 110,' + pulse + ')');
      lg.addColorStop(1, 'rgba(255, 218, 110, 0)');
      g.fillStyle = lg;
      g.beginPath(); g.arc(35, 69, 17, 0, Math.PI * 2); g.fill();
      g.fillStyle = C.dark; g.fillRect(34, 58, 2, 6);
      g.fillStyle = '#ffd966'; roundRect(g, 31, 64, 8, 9, 2); g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1.1; g.stroke();
    }

    // Brass bell by the door
    if (has('bell').length && P.door && P.door.done) {
      g.fillStyle = '#eab308';
      g.beginPath(); g.arc(77, 67, 3.2, Math.PI, 0); g.lineTo(80.8, 72); g.lineTo(73.2, 72); g.closePath(); g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1; g.stroke();
    }

    // Flowers
    has('flower').forEach(function (d, i) {
      const x = [6, 114, 130][i];
      if (!x) return;
      g.strokeStyle = C.leaf; g.lineWidth = 2;
      g.beginPath(); g.moveTo(x, 102); g.lineTo(x, 91); g.stroke();
      g.fillStyle = HEX[d.color || 'pink'];
      for (let a = 0; a < 5; a++) {
        const ang = a * Math.PI * 0.4;
        g.beginPath(); g.arc(x + Math.cos(ang) * 3, 89 + Math.sin(ang) * 3, 2.2, 0, Math.PI * 2); g.fill();
      }
      g.fillStyle = HEX.yellow;
      g.beginPath(); g.arc(x, 89, 1.8, 0, Math.PI * 2); g.fill();
    });

    // Ball
    has('ball').slice(0, 1).forEach(function (d) {
      const bc = HEX[d.color || 'red'];
      g.fillStyle = bc;
      g.beginPath(); g.arc(122, 98, 5, 0, Math.PI * 2); g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1.1; g.stroke();
      g.fillStyle = 'rgba(255,255,255,0.45)';
      g.beginPath(); g.arc(120.5, 96.3, 1.6, 0, Math.PI * 2); g.fill();
    });

    // Bone on porch
    if (has('bone').length) {
      g.fillStyle = '#f5f2e6'; g.strokeStyle = C.ink; g.lineWidth = 1;
      g.fillRect(66, 99, 10, 3);
      g.beginPath(); g.arc(66, 99.5, 2, 0, Math.PI * 2); g.arc(66, 102, 2, 0, Math.PI * 2);
      g.arc(76, 99.5, 2, 0, Math.PI * 2); g.arc(76, 102, 2, 0, Math.PI * 2); g.fill();
    }

    // Water bowl
    if (has('bowl').length) {
      g.fillStyle = '#64748b';
      g.beginPath(); g.moveTo(106, 102); g.lineTo(108, 96); g.lineTo(118, 96); g.lineTo(120, 102); g.closePath(); g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1; g.stroke();
      g.fillStyle = '#38bdf8'; g.fillRect(109, 96, 8, 2);
    }

    // Cactus
    if (has('cactus').length) {
      g.fillStyle = '#4c9a5a'; g.strokeStyle = C.ink; g.lineWidth = 1;
      roundRect(g, 138, 84, 6, 18, 3); g.fill(); g.stroke();
      roundRect(g, 133, 90, 6, 4, 2); g.fill();
      roundRect(g, 143, 88, 6, 4, 2); g.fill();
    }

    // Spotted mushroom
    if (has('mushroom').length) {
      g.fillStyle = '#f1efe6'; g.fillRect(4, 96, 5, 6);
      g.fillStyle = '#e0524d';
      g.beginPath(); g.arc(6.5, 96, 6, Math.PI, 0); g.closePath(); g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1; g.stroke();
      g.fillStyle = '#fff'; g.beginPath(); g.arc(5, 93.5, 1.2, 0, Math.PI * 2); g.arc(8.5, 94, 1, 0, Math.PI * 2); g.fill();
    }

    // Wooden sign
    if (has('sign').length) {
      g.fillStyle = C.woodDark; g.fillRect(150, 88, 3, 14);
      g.fillStyle = C.woodLight; roundRect(g, 142, 78, 19, 11, 2); g.fill();
      g.strokeStyle = C.ink; g.lineWidth = 1; g.stroke();
      g.fillStyle = C.woodDark; g.fillRect(145, 81, 13, 1.8); g.fillRect(145, 84.5, 9, 1.8);
    }

    // Material pile neatly stacked on the right edge
    let y = 102;
    const pile = w.pile || {};
    const stack = function (n, h, draw) { for (let i = 0; i < Math.min(n || 0, 4); i++) { draw(y - h); y -= h; } };
    stack(pile.plank, 4, function (yy) {
      g.fillStyle = C.wood; g.fillRect(157, yy, 20, 3.5);
      g.fillStyle = C.woodDark; g.fillRect(157, yy, 3, 3.5);
      g.strokeStyle = C.ink; g.lineWidth = 0.8; g.strokeRect(157, yy, 20, 3.5);
    });
    stack(pile.brick, 6, function (yy) {
      g.fillStyle = C.brick; g.fillRect(159, yy, 16, 5.5);
      g.strokeStyle = C.mortar; g.lineWidth = 1; g.strokeRect(159, yy, 16, 5.5);
    });
    stack(pile.shingle, 4, function (yy) {
      g.fillStyle = C.shingle; g.fillRect(159, yy, 16, 3.5);
    });
    if (pile.paint) {
      g.fillStyle = '#cbd5e1'; roundRect(g, 162, y - 10, 10, 10, 1.5); g.fill();
      g.fillStyle = '#f8fafc'; g.fillRect(162, y - 10, 10, 2.5);
      g.strokeStyle = C.ink; g.lineWidth = 0.9; g.stroke();
    }
  }

  function workStatus() {
    return worldState && worldState.lastBuild ? WORK[worldState.lastBuild.part] : 'building';
  }

  // Pepper puts on his builder hard hat & mini hammer, trots to the house, and builds!
  function workOnHouse() {
    if (pet.busy && pet.busy !== 'listening') return;
    const was = pet.busy;
    pet.busy = 'working';
    updateStatus();
    drawPepperCanvas(true);
    const done = function () {
      if (pet.busy === 'working') pet.busy = was === 'listening' && chat.open ? 'listening' : null;
      if (pet.mode === 'work') setMode(chat.open ? 'sit' : 'idle');
      updateStatus();
      drawPepperCanvas(true);
    };
    if (reduced) { setTimeout(done, 3000); return; }
    walkTo(HOUSE_DOOR_X + 36, false);
    let n = 0;
    const hammer = setInterval(function () {
      if (pet.mode === 'walk' || pet.mode === 'run') return;
      pet.facing = -1;
      setMode('work');
      spark();
      if (++n > 7) { clearInterval(hammer); done(); }
    }, 440);
  }

  function spark() {
    if (!sparksEl) return;
    const s = el('i', null, n2('tok', 'tap', '✦'));
    s.style.left = (24 + Math.random() * 48) + 'px';
    sparksEl.appendChild(s);
    setTimeout(function () { s.remove(); }, 900);
  }
  function n2() { return arguments[Math.floor(Math.random() * arguments.length)]; }

  function applyWorld(state) {
    if (!state) return;
    const first = worldState === null;
    if (state.catalog) worldCatalog = state.catalog;
    worldState = state;
    const id = state.lastBuild && state.lastBuild.id;
    if (!first && id && id !== seenBuild) workOnHouse();
    seenBuild = id || null;
    houseAnimates = !reduced && (state.decor || []).some(function (d) { return d.item === 'lights' || d.item === 'lantern' || d.item === 'flag'; });
    drawHouse(reduced ? 0 : performance.now());
    schedule();
    noticeChanges(state);
    renderNeed();
    renderProject();
  }

  function fetchWorld() {
    return fetch('/api/pepper/world?visitorId=' + encodeURIComponent(visitorId()))
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(applyWorld)
      .catch(function () { /* the house can wait */ });
  }

  function renderFleet(f) {
    if (!fleetEl) return;
    fleetEl.hidden = !f || !f.updatedAt;
    const lights = fleetEl.querySelector('.ph-leds');
    lights.textContent = '';
    const working = f && f.sessions ? f.sessions.filter(function (s) { return s.state === 'working'; }) : [];
    const priv = f && f.otherWorking ? f.otherWorking : 0;
    const total = Math.min(working.length + priv, 6);
    for (let i = 0; i < total; i++) {
      const led = el('i', i < working.length ? null : 'priv');
      led.style.animationDelay = Math.round(((i * 0.37) % 1.5) * 12) / 12 + 's';
      lights.appendChild(led);
    }
    fleetEl.classList.toggle('on', total > 0);
    const repos = working.map(function (s) { return s.repo; }).filter(function (v, i, a) { return a.indexOf(v) === i; });
    const parts = [];
    if (working.length) parts.push(working.length + ' on ' + repos.join(', '));
    if (f && f.waiting) parts.push(f.waiting + ' waiting on him');
    if (priv) parts.push(priv + ' on other projects');
    fleetEl.title = parts.length ? "david's agents: " + parts.join(', ') + ' (click to ask pepper)' : "david's agents are quiet (click to ask pepper)";
    fleetEl.setAttribute('aria-label', fleetEl.title);
  }

  const POLL_MS = 60000;
  let lastPoll = 0;
  function poll() { lastPoll = Date.now(); fetchWorld(); fetchFleet(); }

  function fetchFleet() {
    return fetch('/api/pepper/fleet')
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(renderFleet)
      .catch(function () { renderFleet(null); });
  }

  // ---- the project strip in the chat panel ----

  let projectEl = null, paletteEl = null, pickedItem = null, needEl = null, houseAnimates = false;
  let sinceYou = [];

  function needText(w) {
    if (w.paused) return 'dog house · on a break';
    if (w.needs && w.needs.length) {
      const n = w.needs[0];
      return 'dog house · needs ' + n.count + ' ' + ITEM_LABEL[n.item] + (n.count > 1 && n.item !== 'paint' ? 's' : '');
    }
    return w.complete ? 'dog house · done, bring decorations' : 'dog house · working on it';
  }

  function renderNeed() {
    if (!needEl || !worldState) return;
    needEl.textContent = needText(worldState);
    needEl.title = 'help pepper build it';
    needEl.hidden = false;
  }

  function noticeChanges(state) {
    const latest = (state.recent || []).reduce(function (m, r) { return Math.max(m, r.ts); }, 0);
    if (!latest) return;
    let seen = 0;
    try { seen = Number(localStorage.getItem('__pepper_house_seen')) || 0; } catch { /* storage blocked */ }
    if (!noticeChanges.done) {
      noticeChanges.done = true;
      if (seen) sinceYou = state.recent.filter(function (r) { return r.ts > seen; }).slice(-2).map(function (r) { return r.text; });
    }
    if (latest > seen) {
      try { localStorage.setItem('__pepper_house_seen', String(latest)); } catch { /* storage blocked */ }
    }
  }

  function showPalette() {
    if (!paletteEl) return;
    paletteEl.hidden = false;
    projectEl.querySelector('.pc-proj-help').setAttribute('aria-expanded', 'true');
    pickedItem = null;
    renderProject();
  }
  const ITEM_LABEL = { plank: 'plank', brick: 'brick', shingle: 'shingle', paint: 'paint', flag: 'flag', lantern: 'lantern', flower: 'flower', ball: 'ball', bone: 'bone', blanket: 'blanket', bowl: 'bowl', lights: 'string lights', bell: 'bell', cactus: 'cactus', mushroom: 'mushroom', sign: 'sign' };

  function buildProject() {
    projectEl = el('div', 'pc-project');
    projectEl.hidden = true;
    const top = el('div', 'pc-proj-top');
    top.appendChild(el('span', 'pc-proj-title', 'building a dog house'));
    top.appendChild(el('span', 'pc-proj-count'));
    const help = el('button', 'pc-proj-help', 'help him');
    help.type = 'button';
    help.setAttribute('aria-expanded', 'false');
    help.addEventListener('click', function () {
      paletteEl.hidden = !paletteEl.hidden;
      help.setAttribute('aria-expanded', String(!paletteEl.hidden));
      pickedItem = null;
      renderProject();
    });
    top.appendChild(help);
    projectEl.appendChild(top);
    projectEl.appendChild(el('div', 'pc-proj-needs'));
    projectEl.appendChild(el('div', 'pc-proj-since'));
    projectEl.appendChild(el('div', 'pc-proj-yours'));
    paletteEl = el('div', 'pc-palette');
    paletteEl.hidden = true;
    projectEl.appendChild(paletteEl);
    return projectEl;
  }

  function renderProject() {
    if (!projectEl || !worldState) return;
    const w = worldState;
    projectEl.hidden = false;
    let done = 0, of = 0;
    Object.keys(w.parts).forEach(function (k) { done += w.parts[k].done; of += w.parts[k].of; });
    projectEl.querySelector('.pc-proj-title').textContent = w.complete ? 'decorating his dog house' : 'building a dog house';
    projectEl.querySelector('.pc-proj-count').textContent = w.complete ? w.helpers + ' helpers' : done + '/' + of;
    const sinceEl = projectEl.querySelector('.pc-proj-since');
    sinceEl.textContent = sinceYou.length ? 'since you were here: ' + sinceYou.join(', ') : '';
    sinceEl.hidden = !sinceEl.textContent;
    const needsEl = projectEl.querySelector('.pc-proj-needs');
    needsEl.textContent = w.paused ? 'on a break for now'
      : w.needs && w.needs.length
        ? 'needs ' + w.needs.map(function (n) { return n.count + ' ' + ITEM_LABEL[n.item] + (n.count > 1 && n.item !== 'paint' ? 's' : ''); }).join(', ')
        : w.complete ? 'finished! bring him something to decorate it' : 'has what he needs, working on it';
    const yours = projectEl.querySelector('.pc-proj-yours');
    yours.textContent = w.yours && w.yours.length ? w.yours[0] : '';
    yours.hidden = !yours.textContent;

    if (paletteEl.hidden) return;
    paletteEl.textContent = '';
    const needed = (w.needs || []).map(function (n) { return n.item; });
    const catalog = worldCatalog.items || Object.keys(ITEM_LABEL);
    if (pickedItem) {
      paletteEl.appendChild(el('div', 'pc-pal-label', 'what color ' + ITEM_LABEL[pickedItem] + '?'));
      const row = el('div', 'pc-swatches');
      Object.keys(HEX).forEach(function (c) {
        const b = el('button', 'pc-swatch');
        b.type = 'button';
        b.style.background = HEX[c];
        b.setAttribute('aria-label', c);
        b.addEventListener('click', function () { giveItem(pickedItem, c); });
        row.appendChild(b);
      });
      paletteEl.appendChild(row);
      return;
    }
    paletteEl.appendChild(el('div', 'pc-pal-label', 'hand him something'));
    const grid = el('div', 'pc-items');
    catalog.forEach(function (item) {
      const b = el('button', 'pc-item' + (needed.indexOf(item) >= 0 ? ' needed' : ''), ITEM_LABEL[item] || item);
      b.type = 'button';
      b.addEventListener('click', function () {
        const colored = (worldCatalog.colored || []).indexOf(item) >= 0;
        if (colored) { pickedItem = item; renderProject(); } else giveItem(item, null);
      });
      grid.appendChild(b);
    });
    paletteEl.appendChild(grid);
  }

  let worldCatalog = { colored: ['paint', 'flag', 'flower', 'ball', 'blanket'] };
  let tz = null;
  try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch { /* fine */ }

  const THANKS = {
    plank: '*grabs the plank* perfect, thank you!',
    brick: '*nudges the brick into place* thank you!',
    shingle: '*carries the shingle up* the roof thanks you',
    paint: '*sniffs the paint can* ooh. thank you!',
  };

  async function giveItem(item, color) {
    pickedItem = null;
    paletteEl.hidden = true;
    projectEl.querySelector('.pc-proj-help').setAttribute('aria-expanded', 'false');
    let data = null;
    try {
      const res = await fetch('/api/pepper/world/give', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ visitorId: visitorId(), item: item, color: color, timezone: tz }),
      });
      data = await res.json();
    } catch { /* offline */ }
    if (data && data.ok) {
      const decor = (worldCatalog.decor || []).indexOf(item) >= 0;
      addPepper(data.built && THANKS[item] ? THANKS[item]
        : decor ? '*wag* for my house? i love it. thank you!'
          : '*adds it to the pile* thank you!');
      playEmote(data.built ? 'working' : 'happy');
      applyWorld(data.state);
    } else if (data && data.reason === 'limited') {
      addPepper("you've already helped a lot today. come back tomorrow? *wag*");
    } else if (data && data.reason === 'full') {
      addPepper("i already have plenty of those! maybe something else? *tilt*");
      applyWorld(data.state);
    } else {
      addPepper(FALLBACK);
    }
  }

  // ============================================================
  // Page awareness & gentle section spotlighting
  // ============================================================

  function currentPageSection() {
    const headings = document.querySelectorAll('h1, h2.section-title, article.feature h3, .project-name');
    let best = null;
    let bestDist = Infinity;
    const mid = window.innerHeight * 0.38;
    for (let i = 0; i < headings.length; i++) {
      const r = headings[i].getBoundingClientRect();
      if (r.bottom < 0 || r.top > window.innerHeight) continue;
      const d = Math.abs(r.top - mid);
      if (d < bestDist) { bestDist = d; best = headings[i].textContent.trim(); }
    }
    return best ? best.slice(0, 60) : null;
  }

  const HIGHLIGHT_SELECTORS = {
    about: 'header',
    writing: '.writing, .latest-writing, a[href^="/blog"]',
    projects: 'section.projects',
    g55: '[data-umami-event-project="g55"]',
    longhouse: '[data-umami-event-project="longhouse"]',
    rayban: '[data-umami-event-project="rayban"]',
    hdrpop: '[data-umami-event-project="hdrpop"]',
    floodmap: '[data-umami-event-project="floodmap"]',
  };

  function spotlightTarget(key) {
    if (!key || !HIGHLIGHT_SELECTORS[key]) return;
    const hit = document.querySelector(HIGHLIGHT_SELECTORS[key]);
    if (!hit) return;
    const card = hit.closest('article.feature, a.project, section, header') || hit;
    try { card.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'center' }); } catch { /* ignore */ }
    card.classList.remove('pepper-spotlight');
    void card.offsetWidth;
    card.classList.add('pepper-spotlight');
    setTimeout(function () { card.classList.remove('pepper-spotlight'); }, 2400);
  }

  // ============================================================
  // Voice: one thought on arrival
  // ============================================================

  let bubbleTimer = 0;
  function say(text, ms) {
    if (chat.open || !text) return;
    bubble.textContent = '';
    appendRich(bubble, text, true);
    bubble.hidden = false;
    const r = stage.getBoundingClientRect();
    const br = bubble.getBoundingClientRect();
    const anchor = r.left + pet.x + pet.displayW / 2 - br.left;
    bubble.style.setProperty('--tail', Math.max(18, Math.min(br.width - 18, anchor)) + 'px');
    requestAnimationFrame(function () { bubble.classList.add('on'); });
    clearTimeout(bubbleTimer);
    bubbleTimer = setTimeout(hideBubble, ms || 7000);
  }

  function hideBubble() {
    clearTimeout(bubbleTimer);
    bubble.classList.remove('on');
    setTimeout(function () { if (!bubble.classList.contains('on')) bubble.hidden = true; }, 250);
  }

  function browserName(s) {
    if (!s) return null;
    if (s.includes('Firefox')) return 'Firefox';
    if (s.includes('Edg/')) return 'Edge';
    if (s.includes('Safari') && !s.includes('Chrome')) return 'Safari';
    if (s.includes('Chrome')) return 'Chrome';
    return null;
  }

  function visitorTraits() {
    let timezone = null;
    try { timezone = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch { /* fine */ }
    return {
      timezone: timezone,
      language: navigator.language || null,
      device: { type: window.matchMedia('(pointer: coarse)').matches && window.innerWidth < 820 ? 'mobile' : 'desktop' },
      browser: { name: browserName(navigator.userAgent) },
    };
  }

  async function hello() {
    try {
      const res = await fetch('/api/pepper/hello', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          visitorId: visitorId(),
          page: location.pathname,
          referrer: document.referrer || null,
          hour: new Date().getHours(),
          weekday: new Date().toLocaleDateString('en-US', { weekday: 'long' }),
          traits: visitorTraits(),
        }),
      });
      const data = res.ok ? await res.json() : null;
      if (data && data.thought && !chat.unread && !chat.open) say(data.thought);
    } catch { /* a quiet dog is fine */ }
  }

  // ============================================================
  // Chat panel (with live agentic tool traces & rich link cards)
  // ============================================================

  function scrollDown() { log.scrollTop = log.scrollHeight; }
  function add(node) { log.appendChild(node); scrollDown(); return node; }

  function addPepper(text) {
    const m = el('div', 'pc-msg from-pepper');
    appendRich(m, text, true);
    return add(m);
  }

  function addVisitor(text) {
    const m = el('div', 'pc-msg from-visitor');
    appendRich(m, text, false);
    return add(m);
  }

  const KIND_BADGE = { post: 'post', project: 'project', digest: 'hn brief', repo: 'repo' };
  function addCards(cards) {
    if (!Array.isArray(cards) || !cards.length) return;
    const wrap = el('div', 'pc-cards');
    cards.slice(0, 2).forEach(function (c) {
      if (!c || !c.url || !c.title) return;
      const a = el('a', 'pc-link-card');
      a.href = c.url;
      if (/^https?:/i.test(c.url) && c.url.indexOf(location.origin) !== 0) {
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
      }
      const meta = el('span', 'pc-lc-top');
      meta.appendChild(el('span', 'pc-lc-kind', KIND_BADGE[c.kind] || 'link'));
      meta.insertAdjacentHTML('beforeend', ARROW);
      a.appendChild(meta);
      a.appendChild(el('b', 'pc-lc-title', c.title));
      if (c.subtitle) a.appendChild(el('span', 'pc-lc-sub', c.subtitle));
      wrap.appendChild(a);
    });
    if (wrap.childNodes.length) add(wrap);
  }

  function formatWhen(d) {
    if (Date.now() - d.getTime() < 60000) return 'just now';
    return d.toDateString() === new Date().toDateString()
      ? d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
      : d.toLocaleDateString([], { month: 'short', day: 'numeric' });
  }

  function addDavid(text, ts) {
    const card = el('div', 'pc-letter');
    card.appendChild(el('div', 'pc-k', 'Letter from David'));
    const p = el('p');
    appendRich(p, text, false);
    card.appendChild(p);
    if (ts && (!chat.lastDavidTs || ts > chat.lastDavidTs)) chat.lastDavidTs = ts;
    card.appendChild(el('div', 'pc-sig', 'David · ' + formatWhen(ts ? new Date(ts) : new Date())));
    return add(card);
  }

  function addStatus(status) {
    const row = el('div', 'pc-status');
    if (status === 'sent') {
      row.classList.add('ok');
      row.innerHTML = ENVELOPE;
      row.appendChild(el('b', null, 'carried to david'));
    } else {
      row.classList.add('muted');
      row.appendChild(el('span', null, status === 'limited'
        ? 'pepper has carried enough letters for now. try again later.'
        : "the letter didn't make it. try again in a bit."));
    }
    return add(row);
  }

  let typingEl = null, traceEl = null;
  function showTyping() {
    if (typingEl) return;
    typingEl = el('div', 'pc-typing');
    typingEl.setAttribute('aria-label', 'Pepper is thinking');
    typingEl.innerHTML = '<i></i><i></i><i></i>';
    add(typingEl);
  }
  function showTrace(trace) {
    if (!trace || !trace.label) return;
    if (!traceEl) {
      traceEl = el('div', 'pc-trace');
      if (typingEl && typingEl.parentNode === log) log.insertBefore(traceEl, typingEl);
      else add(traceEl);
    }
    const row = el('div', 'pc-trace-step');
    row.appendChild(el('span', 'pc-trace-arrow', '↳'));
    row.appendChild(el('span', null, trace.label));
    traceEl.appendChild(row);
    scrollDown();
    pet.traceLabel = trace.label;
    pet.toolGear = trace.gear || 'glasses';
    updateStatus();
    drawPepperCanvas(true);
  }
  function hideTyping() {
    if (typingEl) { typingEl.remove(); typingEl = null; }
    if (traceEl) { traceEl.classList.add('is-done'); traceEl = null; }
    pet.traceLabel = null;
    pet.toolGear = null;
    drawPepperCanvas(true);
  }

  function clearChips() { if (chat.chips) { chat.chips.remove(); chat.chips = null; } }

  function addChips(options) {
    clearChips();
    if (!Array.isArray(options) || options.length === 0) return;
    const wrap = el('div', 'pc-chips');
    options.slice(0, 3).forEach(function (opt) {
      if (typeof opt !== 'string' || !opt.trim()) return;
      const b = el('button', 'pc-chip', opt.trim());
      b.type = 'button';
      b.addEventListener('click', function () { send(opt.trim(), 'option'); });
      wrap.appendChild(b);
    });
    if (wrap.childNodes.length) chat.chips = add(wrap);
  }

  function addContactCard() {
    if (chat.contactEmail || chat.askedContact) return;
    chat.askedContact = true;

    const card = el('form', 'pc-card');
    card.noValidate = true;
    const id = 'pc-contact-' + Date.now();
    const label = el('label', null, 'Where should his reply go?');
    label.htmlFor = id;
    const row = el('div', 'pc-row');
    const field = el('input');
    field.type = 'email';
    field.id = id;
    field.autocomplete = 'email';
    field.inputMode = 'email';
    field.placeholder = 'you@example.com';
    field.required = true;
    const btn = el('button', 'pc-btn', 'Send');
    btn.type = 'submit';
    row.appendChild(field);
    row.appendChild(btn);
    const err = el('div', 'pc-err');
    err.hidden = true;
    card.appendChild(label);
    card.appendChild(row);
    card.appendChild(err);
    card.appendChild(el('div', 'pc-fine', 'only david sees it. or just type it in the chat.'));

    if (chat.telegramLink) {
      const tg = el('a', 'pc-tg');
      tg.href = chat.telegramLink;
      tg.target = '_blank';
      tg.rel = 'noopener noreferrer';
      tg.innerHTML = TG;
      tg.appendChild(document.createTextNode(IN_APP ? 'open in your browser first to use telegram' : 'get his reply on telegram'));
      card.appendChild(tg);
    }

    card.addEventListener('submit', async function (e) {
      e.preventDefault();
      const email = field.value.trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        err.textContent = "That doesn't look like an email address.";
        err.hidden = false;
        field.focus();
        return;
      }
      err.hidden = true;
      btn.disabled = true;
      field.disabled = true;
      const ok = await saveContact(email);
      if (ok) {
        card.remove();
        addPepper('got it. his reply goes to ' + ok + ' *tail wag*');
      } else {
        btn.disabled = false;
        field.disabled = false;
        err.textContent = "Couldn't save that. Check the address and try again.";
        err.hidden = false;
      }
    });

    add(card);
  }

  function buildPanel() {
    panel = el('div', 'pepper-panel');
    panel.id = 'pepper-panel';
    panel.hidden = true;
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-label', 'Chat with Pepper');

    const head = el('div', 'pc-head');
    const who = el('div', 'pc-who');
    who.appendChild(el('b', null, 'Chat with Pepper'));
    who.appendChild(el('small', null, 'reads posts · carries notes'));
    head.appendChild(who);

    gearPanelBtn = el('button', 'pc-gear-pill' + (pet.wardrobe !== 'auto' ? ' is-active' : ''), WARDROBE_LABEL[pet.wardrobe]);
    gearPanelBtn.type = 'button';
    gearPanelBtn.title = 'Swap Pepper’s layered gear';
    gearPanelBtn.addEventListener('click', cycleWardrobe);
    head.appendChild(gearPanelBtn);

    const x = el('button', 'pc-close');
    x.type = 'button';
    x.setAttribute('aria-label', 'Close chat');
    x.innerHTML = '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M3 3l8 8M11 3l-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>';
    x.addEventListener('click', close);
    head.appendChild(x);

    log = el('div', 'pc-log');
    log.setAttribute('role', 'log');
    log.setAttribute('aria-live', 'polite');

    form = el('form', 'pc-composer');
    input = el('input');
    input.type = 'text';
    input.autocomplete = 'off';
    input.maxLength = MAX_LEN;
    input.placeholder = 'Ask about a post, fleet, or “tell david…”';
    input.setAttribute('aria-label', 'Message Pepper');
    sendBtn = el('button', 'pc-send');
    sendBtn.type = 'submit';
    sendBtn.setAttribute('aria-label', 'Send');
    sendBtn.innerHTML = ARROW;
    form.appendChild(input);
    form.appendChild(sendBtn);
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      input.value = '';
      send(text, 'typed');
    });

    panel.appendChild(head);
    panel.appendChild(buildProject());
    panel.appendChild(log);
    panel.appendChild(form);
    panel.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { e.stopPropagation(); close(); }
    });
  }

  async function open() {
    if (chat.open) return;
    chat.open = true;
    lastFocus = document.activeElement;
    hideBubble();
    panel.hidden = false;
    root.classList.add('is-open');
    home.setAttribute('aria-expanded', 'true');
    setUnread(false);
    letterRead();
    poke();
    if (!pet.busy) pet.busy = 'listening';
    pet.facing = -1;
    if (pet.mode !== 'run') setMode('sit');
    updateStatus();
    markSeen();

    if (!chat.loaded) {
      chat.loaded = true;
      await loadHistory();
    }
    scrollDown();
    input.focus();
  }

  function close() {
    if (!chat.open) return;
    chat.open = false;
    panel.hidden = true;
    root.classList.remove('is-open');
    home.setAttribute('aria-expanded', 'false');
    if (pet.busy === 'listening' || pet.busy === 'thinking') pet.busy = null;
    updateStatus();
    if (lastFocus && lastFocus.focus && document.contains(lastFocus)) lastFocus.focus();
    else home.focus();
  }

  function setUnread(on) {
    chat.unread = on;
    dotEl.hidden = !on;
    home.setAttribute('aria-label', on ? 'Pepper has a letter from David for you' : 'Talk to Pepper, David’s dog');
  }

  // ============================================================
  // Server (with SSE agentic tool-trace streaming)
  // ============================================================

  function fetchHistory() {
    if (!chat.historyPromise) {
      chat.historyPromise = fetch('/api/pepper/history?visitorId=' + encodeURIComponent(visitorId()))
        .then(function (r) { return r.ok ? r.json() : null; })
        .catch(function () { return null; });
    }
    return chat.historyPromise;
  }

  function markSeen() {
    if (!chat.lastDavidTs) return;
    try { localStorage.setItem('__pepper_seen', String(chat.lastDavidTs)); } catch { /* ignore */ }
  }

  async function loadHistory() {
    const data = await fetchHistory();
    const messages = (data && Array.isArray(data.messages)) ? data.messages : [];
    if (data) {
      chat.contactEmail = data.contactEmail || null;
      chat.telegramLink = data.telegramLink || null;
      chat.relayed = !!data.relayed;
    }
    if (messages.length === 0) {
      addPepper(GREETING);
      addChips(['what is david building?', 'summarize a blog post', 'help with your house']);
    } else {
      messages.forEach(function (m) {
        if (!m || typeof m.text !== 'string') return;
        if (m.from === 'visitor') addVisitor(m.text);
        else if (m.from === 'david') addDavid(m.text, m.ts);
        else addPepper(m.text);
      });
    }
    if (chat.relayed) openStream();
    markSeen();
  }

  async function saveContact(email) {
    try {
      const res = await fetch('/api/pepper/contact', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ visitorId: visitorId(), email: email }),
      });
      if (!res.ok) return null;
      const data = await res.json();
      chat.contactEmail = data.email || email;
      return chat.contactEmail;
    } catch {
      return null;
    }
  }

  async function streamChatRequest(payload, onTrace) {
    const res = await fetch('/api/pepper/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify(payload),
    });
    if (!res.ok || !res.body || typeof TextDecoder === 'undefined') {
      const fb = await fetch('/api/pepper/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      let j = null;
      try { j = await fb.json(); } catch { j = null; }
      return { status: fb.status, data: j };
    }
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    let finalData = null;
    let finalStatus = 200;
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buf += dec.decode(chunk.value, { stream: true });
      const blocks = buf.split('\n\n');
      buf = blocks.pop() || '';
      for (let i = 0; i < blocks.length; i++) {
        const lines = blocks[i].split('\n');
        let ev = 'message', dataStr = '';
        for (let j = 0; j < lines.length; j++) {
          if (lines[j].startsWith('event:')) ev = lines[j].slice(6).trim();
          else if (lines[j].startsWith('data:')) dataStr += lines[j].slice(5).trim();
        }
        if (!dataStr) continue;
        let parsed = null;
        try { parsed = JSON.parse(dataStr); } catch { continue; }
        if (ev === 'trace') onTrace(parsed);
        else if (ev === 'done') {
          finalStatus = parsed.status || 200;
          finalData = parsed;
        }
      }
    }
    return { status: finalStatus, data: finalData };
  }

  async function send(text, via) {
    if (chat.sending) return;
    text = String(text).slice(0, MAX_LEN);
    chat.sending = true;
    sendBtn.disabled = true;
    clearChips();
    addVisitor(text);
    showTyping();
    pet.busy = 'thinking';
    if (pet.mode !== 'run') setMode('alert');
    updateStatus();
    drawPepperCanvas(true);

    let data = null;
    let status = 0;
    try {
      const out = await streamChatRequest(
        { visitorId: visitorId(), text: text, page: location.pathname, section: currentPageSection(), via: via, timezone: tz },
        showTrace
      );
      status = out.status;
      data = out.data;
    } catch {
      status = 0;
    }

    hideTyping();
    chat.sending = false;
    sendBtn.disabled = false;
    if (pet.busy === 'thinking') pet.busy = chat.open ? 'listening' : null;
    if (pet.mode === 'alert') setMode('sit');

    if (status === 200 && data && typeof data.say === 'string') {
      if (data.say) addPepper(data.say);
      if (data.cards && data.cards.length) addCards(data.cards);
      if (data.relay && data.relay.status) {
        addStatus(data.relay.status);
        if (data.relay.status === 'sent') {
          chat.relayed = true;
          openStream();
          runOffWithNote();
        }
      }
      if ('contactEmail' in data) chat.contactEmail = data.contactEmail || chat.contactEmail;
      if (data.telegramLink) chat.telegramLink = data.telegramLink;
      if (data.askContact && !chat.contactEmail) addContactCard();
      if (data.world && data.world.state) applyWorld(data.world.state);
      if (data.emote && !(data.relay && data.relay.status === 'sent')) playEmote(data.emote);
      if (data.highlight) spotlightTarget(data.highlight);
      addChips(data.options);
    } else if (data && typeof data.say === 'string' && data.say) {
      addPepper(data.say);
    } else {
      addPepper(FALLBACK);
    }
    updateStatus();
    drawPepperCanvas(true);
    if (chat.open) input.focus();
  }

  function openStream() {
    if (chat.es || typeof EventSource === 'undefined') return;
    const es = new EventSource('/api/pepper/stream?visitorId=' + encodeURIComponent(visitorId()));
    chat.es = es;
    es.addEventListener('david', function (ev) {
      let msg;
      try { msg = JSON.parse(ev.data); } catch { return; }
      if (msg && typeof msg.text === 'string') onDavidReply(msg);
    });
    es.addEventListener('open', catchUp);
  }

  async function catchUp() {
    let data = null;
    try {
      const res = await fetch('/api/pepper/history?visitorId=' + encodeURIComponent(visitorId()));
      data = res.ok ? await res.json() : null;
    } catch { return; }
    const msgs = data && Array.isArray(data.messages) ? data.messages : [];
    msgs.forEach(function (m) {
      if (m && m.from === 'david' && typeof m.text === 'string' && (!chat.lastDavidTs || m.ts > chat.lastDavidTs)) onDavidReply(m);
    });
  }

  function onDavidReply(msg) {
    if (msg.ts && (!chat.lastDavidTs || msg.ts > chat.lastDavidTs)) chat.lastDavidTs = msg.ts;
    if (!chat.loaded) {
      chat.historyPromise = null;
      setUnread(true);
      arriveWithLetter();
      say('*ears perk* david wrote back! ' + TAP + ' me', 9000);
      return;
    }
    if (chat.open) {
      addPepper('*drops letter* he wrote back!');
      addDavid(msg.text, msg.ts);
      markSeen();
      if (!reduced) {
        pet.x = pet.width + 4;
        pet.carrying = true;
        pet.busy = 'letter';
        drawPepperCanvas(true);
        walkTo(maxX() * 0.58, true);
        setTimeout(letterRead, 2200);
      }
    } else {
      addPepper('*drops letter* he wrote back!');
      addDavid(msg.text, msg.ts);
      setUnread(true);
      arriveWithLetter();
      say('*ears perk* david wrote back! ' + TAP + ' me', 9000);
    }
  }

  // ============================================================
  // Start
  // ============================================================

  function init() {
    root = el('div', 'pepper');
    root.dataset.mode = 'sit';
    root.dataset.tod = timeOfDayBucket();
    if (reduced) root.classList.add('still');

    bubble = el('div', 'pepper-bubble');
    bubble.hidden = true;
    bubble.setAttribute('role', 'status');
    bubble.addEventListener('click', open);

    buildHome();
    buildPanel();
    root.appendChild(panel);
    root.appendChild(bubble);
    root.appendChild(home);
    document.body.appendChild(root);

    loadSpriteAssets();
    visitorId();
    measure();
    pet.x = maxX() * 0.72;
    pet.targetX = pet.x;
    pet.lastPoke = performance.now();
    render();

    if ('ResizeObserver' in window) new ResizeObserver(measure).observe(stage);
    else window.addEventListener('resize', measure);

    if (!reduced) {
      pet.nextThink = performance.now() + 1500;
      window.addEventListener('pointermove', onPointerMove, { passive: true });
      if (window.Energy) window.Energy.watch(onEnergy);
      else schedule();
    }

    poll();
    setInterval(function () { if (energy !== 'still' && !document.hidden) poll(); }, POLL_MS);

    fetch('/api/pepper/day')
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.statuses) return;
        dayLines = d.statuses;
        pet.line = lineFor(pet.mode);
        updateStatus();
      })
      .catch(function () { /* fixed lines are fine */ });

    if (/[?&]pepper=open\b/.test(location.search)) {
      try { history.replaceState(null, '', location.pathname + location.hash); } catch { /* ignore */ }
      open();
    }

    fetchHistory().then(function (data) {
      let letterWaiting = false;
      if (data && data.relayed) {
        chat.relayed = true;
        const msgs = Array.isArray(data.messages) ? data.messages : [];
        msgs.forEach(function (m) { if (m && m.from === 'david' && m.ts > (chat.lastDavidTs || 0)) chat.lastDavidTs = m.ts; });
        const last = msgs[msgs.length - 1];
        if (last && last.from === 'david') {
          let seen = null;
          try { seen = localStorage.getItem('__pepper_seen'); } catch { /* ignore */ }
          letterWaiting = String(last.ts) !== seen && !chat.open;
        }
        openStream();
      }
      if (letterWaiting) {
        setUnread(true);
        pet.busy = 'letter';
        pet.carrying = true;
        updateStatus();
        drawPepperCanvas(true);
        render();
        setTimeout(function () { say('*wag* david wrote back while you were gone. ' + TAP + ' me', 9000); }, 1200);
      }
      setTimeout(hello, 1400);
    });
  }

  window.PepperChat = {
    open: open,
    close: close,
    isOpen: function () { return chat.open; },
    tossTreat: tossTreat,
    setGear: setGear,
    setMode: setMode,
    playEmote: playEmote,
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
