/* Cairns Consultancy — shared behaviour for every page */
(function () {
  'use strict';

  var doc = document.documentElement;
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ── Scroll: progress bar, header shadow, floating button, hero parallax ── */
  var progress = document.getElementById('progress');
  var header = document.querySelector('.site-header');
  var floatCta = document.querySelector('.float-cta');
  var footer = document.querySelector('.site-footer');
  var footerInView = false;
  var parallax = reduceMotion ? null : document.querySelector('[data-parallax]');
  var wide = window.matchMedia('(min-width: 961px)');
  var ticking = false;

  function onScroll() {
    var y = window.scrollY || window.pageYOffset;
    var max = doc.scrollHeight - doc.clientHeight;
    if (progress) progress.style.transform = 'scaleX(' + (max > 0 ? Math.min(y / max, 1) : 0) + ')';
    if (header) header.classList.toggle('is-scrolled', y > 8);
    if (floatCta) floatCta.classList.toggle('is-visible', y > 600 && !footerInView);
    if (parallax) parallax.style.transform = wide.matches ? 'translate3d(0,' + (Math.min(y, 900) * 0.06).toFixed(1) + 'px,0)' : '';
    ticking = false;
  }
  window.addEventListener('scroll', function () {
    if (!ticking) { ticking = true; window.requestAnimationFrame(onScroll); }
  }, { passive: true });
  window.addEventListener('resize', onScroll, { passive: true });
  onScroll();

  /* ── Videos (Speaking page): nothing loads from YouTube until a video is played ── */
  var stage = document.querySelector('[data-video-stage]');
  if (stage) {
    var play = function (src, title) {
      var frame = document.createElement('iframe');
      frame.src = src;
      frame.title = title || 'Video';
      frame.allow = 'autoplay; fullscreen; picture-in-picture; encrypted-media';
      frame.allowFullscreen = true;
      stage.innerHTML = '';
      stage.appendChild(frame);
    };
    var poster = stage.querySelector('.video-poster');
    if (poster) poster.addEventListener('click', function () { play(poster.dataset.src, poster.dataset.title); });
    var thumbs = document.querySelectorAll('.video-thumb');
    /* Title, running time and takeaway of the video that is playing (only when Kate has filled them in) */
    var info = document.querySelector('[data-video-info]');
    var showInfo = function (thumb) {
      if (!info) return;
      info.textContent = '';
      var title = document.createElement('p');
      title.className = 'video-info-title';
      title.appendChild(document.createTextNode(thumb.dataset.title || ''));
      if (thumb.dataset.duration) {
        var time = document.createElement('span');
        var said = document.createElement('span');
        time.className = 'video-time';
        said.className = 'visually-hidden';
        said.textContent = 'Running time ';
        time.appendChild(said);
        time.appendChild(document.createTextNode(thumb.dataset.duration));
        title.appendChild(document.createTextNode(' '));
        title.appendChild(time);
      }
      info.appendChild(title);
      if (thumb.dataset.takeaway) {
        var take = document.createElement('p');
        take.className = 'video-info-takeaway';
        take.textContent = thumb.dataset.takeaway;
        info.appendChild(take);
      }
    };
    Array.prototype.forEach.call(thumbs, function (thumb) {
      thumb.addEventListener('click', function () {
        Array.prototype.forEach.call(thumbs, function (t) {
          t.classList.toggle('is-active', t === thumb);
          t.setAttribute('aria-pressed', t === thumb ? 'true' : 'false');
        });
        showInfo(thumb);
        play(thumb.dataset.src, thumb.dataset.title);
        if (stage.getBoundingClientRect().top < 0) stage.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
      });
    });
  }

  /* Hide the floating button while the footer is on screen, so it never covers the footer text */
  if (floatCta && footer && 'IntersectionObserver' in window) {
    new IntersectionObserver(function (entries) {
      footerInView = entries[0].isIntersecting;
      onScroll();
    }).observe(footer);
  }

  /* ── Mobile menu ── */
  var burger = document.querySelector('.burger');
  var drawer = document.getElementById('drawer');
  function setMenu(open) {
    if (!burger || !drawer) return;
    burger.setAttribute('aria-expanded', String(open));
    burger.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    drawer.classList.toggle('is-open', open);
    doc.classList.toggle('menu-open', open);
  }
  if (burger && drawer) {
    burger.addEventListener('click', function () {
      setMenu(burger.getAttribute('aria-expanded') !== 'true');
    });
    drawer.addEventListener('click', function (e) {
      if (e.target.closest('a')) setMenu(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && drawer.classList.contains('is-open')) { setMenu(false); burger.focus(); }
    });
    wide.addEventListener('change', function (e) { if (e.matches) setMenu(false); });
  }

  /* ── A link to a closed accordion (e.g. impact#records) opens it, so the visitor lands on its contents ── */
  function openTarget() {
    var id = decodeURIComponent(location.hash.slice(1)), el = id && document.getElementById(id);
    if (el && el.tagName === 'DETAILS' && !el.open) el.open = true;
  }
  openTarget();
  window.addEventListener('hashchange', openTarget);

  /* ── Reveal on scroll ── */
  var reveals = document.querySelectorAll('.reveal');
  if (reduceMotion || !('IntersectionObserver' in window)) {
    reveals.forEach(function (el) { el.classList.add('is-in'); });
  } else {
    var revealObs = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) { entry.target.classList.add('is-in'); revealObs.unobserve(entry.target); }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -5% 0px' });
    reveals.forEach(function (el) { revealObs.observe(el); });
  }

  /* ── Counting numbers (e.g. 50%) ── */
  var counters = document.querySelectorAll('[data-count]');
  if (counters.length && !reduceMotion && 'IntersectionObserver' in window) {
    var countObs = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target;
        var raw = el.getAttribute('data-count');
        var target = parseFloat(raw);
        var decimals = (raw.split('.')[1] || '').length;   /* 2.5 counts up as 0.0 … 2.5 */
        var suffix = el.getAttribute('data-suffix') || '';
        var t0 = null;
        countObs.unobserve(el);
        if (isNaN(target)) return;
        function step(ts) {
          if (t0 === null) t0 = ts;
          var p = Math.min((ts - t0) / 1600, 1);
          var eased = 1 - Math.pow(1 - p, 3);
          el.textContent = (eased * target).toFixed(decimals) + suffix;
          if (p < 1) window.requestAnimationFrame(step);
        }
        el.textContent = (0).toFixed(decimals) + suffix;
        window.requestAnimationFrame(step);
      });
    }, { threshold: 0.6 });
    counters.forEach(function (el) { countObs.observe(el); });
  }

  /* ── Testimonial carousel ── */
  var carousel = document.querySelector('[data-carousel]');
  if (carousel) {
    var slides = Array.prototype.slice.call(carousel.querySelectorAll('.tc-slide'));
    var track = carousel.querySelector('.tc-track');
    var bar = carousel.querySelector('.tc-progress span');
    var count = carousel.querySelector('.tc-count');
    var pauseBtn = carousel.querySelector('[data-tc="pause"]');
    var prevBtn = carousel.querySelector('[data-tc="prev"]');
    var nextBtn = carousel.querySelector('[data-tc="next"]');
    var DURATION = 7000;
    var current = 0, userPaused = reduceMotion, hoverPaused = false, rafId = null, t0 = null, elapsed = 0;

    function render() {
      slides.forEach(function (s, i) {
        var active = i === current;
        s.classList.toggle('is-active', active);
        s.setAttribute('aria-hidden', String(!active));
      });
      if (count) count.textContent = (current + 1) + ' / ' + slides.length;
    }
    function go(n) {
      current = (n + slides.length) % slides.length;
      elapsed = 0; t0 = null;
      if (bar) bar.style.transform = 'scaleX(0)';
      render();
    }
    function tick(ts) {
      if (t0 === null) t0 = ts - elapsed;
      elapsed = ts - t0;
      if (bar) bar.style.transform = 'scaleX(' + Math.min(elapsed / DURATION, 1) + ')';
      if (elapsed >= DURATION) go(current + 1);
      rafId = window.requestAnimationFrame(tick);
    }
    function sync() {
      var run = !userPaused && !hoverPaused && slides.length > 1;
      if (run && rafId === null) { t0 = null; rafId = window.requestAnimationFrame(tick); }
      if (!run && rafId !== null) { window.cancelAnimationFrame(rafId); rafId = null; }
      if (track) track.setAttribute('aria-live', run ? 'off' : 'polite');
      if (pauseBtn) {
        pauseBtn.setAttribute('aria-pressed', String(userPaused));
        pauseBtn.setAttribute('aria-label', userPaused ? 'Play testimonials' : 'Pause testimonials');
      }
    }
    if (pauseBtn) pauseBtn.addEventListener('click', function () { userPaused = !userPaused; sync(); });
    if (prevBtn) prevBtn.addEventListener('click', function () { go(current - 1); });
    if (nextBtn) nextBtn.addEventListener('click', function () { go(current + 1); });
    carousel.addEventListener('mouseenter', function () { hoverPaused = true; sync(); });
    carousel.addEventListener('mouseleave', function () { hoverPaused = false; sync(); });
    carousel.addEventListener('focusin', function () { hoverPaused = true; sync(); });
    carousel.addEventListener('focusout', function (e) {
      if (!carousel.contains(e.relatedTarget)) { hoverPaused = false; sync(); }
    });
    render();
    sync();
  }

  /* ── Contact form (Formspree) ── */
  var form = document.getElementById('contactForm');
  if (form) {
    /* contact?service=inspire (or align, embed, other) chooses that enquiry type. The options carry data-service
       (inspire, align, embed, other); older links that say speaking, workshops or project point at the same options. */
    var aliases = { speaking: 'inspire', keynote: 'inspire', workshops: 'align', workshop: 'align', training: 'align',
                    project: 'embed', projects: 'embed', advice: 'embed', advisory: 'embed' };
    var wanted = (new URLSearchParams(window.location.search).get('service') || '').toLowerCase().replace(/[^a-z]/g, '');
    wanted = aliases[wanted] || wanted;
    var option = wanted ? form.querySelector('select[name="service"] option[data-service="' + wanted + '"]') : null;
    if (option) option.selected = true;

    var btn = form.querySelector('button[type="submit"]');
    var ok = document.getElementById('form-success');
    var err = document.getElementById('form-error');
    var sending = false;

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (sending) return;
      if (!form.checkValidity()) { form.reportValidity(); return; }
      sending = true;
      var label = btn.innerHTML;
      ok.hidden = true;
      err.hidden = true;
      btn.disabled = true;
      btn.textContent = 'Sending…';
      form.setAttribute('aria-busy', 'true');
      var ctrl = window.AbortController ? new AbortController() : null;
      var timer = ctrl ? window.setTimeout(function () { ctrl.abort(); }, 20000) : null;   /* never sit on 'Sending…' for ever */

      function finish() {
        sending = false;
        form.removeAttribute('aria-busy');
        if (timer) window.clearTimeout(timer);
      }
      function show(el) {
        el.hidden = false;
        el.focus({ preventScroll: true });
        el.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'nearest' });
      }

      fetch(form.action, { method: 'POST', headers: { Accept: 'application/json' }, body: new FormData(form), signal: ctrl ? ctrl.signal : undefined })
        .then(function (res) {
          return res.json().catch(function () { return {}; }).then(function (data) {
            /* The thank-you appears only when Formspree itself says the message was accepted */
            if (!res.ok || data.ok !== true) throw new Error('Not sent');
          });
        })
        .then(function () {
          finish();
          form.querySelectorAll('input, select, textarea').forEach(function (el) { el.disabled = true; });
          btn.style.display = 'none';
          show(ok);
        })
        .catch(function () {
          finish();
          btn.disabled = false;
          btn.innerHTML = label;
          show(err);
        });
    });
  }

  /* ── Listen (Media): the radio clip. Clicking the photo plays or pauses it; the slim bar under the words
        has a play/pause button and a slider to skip around. Without this script the browser's own player shows. ── */
  document.querySelectorAll('.listen-card').forEach(function (card) {
    var audio = card.querySelector('audio'), bar = card.querySelector('.player');
    if (!audio || !bar) return;
    var photo = card.querySelector('.listen-photo'), btn = bar.querySelector('.player-toggle'),
        label = btn.querySelector('[data-label]'), seek = bar.querySelector('.player-seek'),
        now = bar.querySelector('[data-current]'), end = bar.querySelector('[data-duration]'), dragging = false;
    function clock(s) { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }
    function length() { return isFinite(audio.duration) && audio.duration > 0 ? audio.duration : +seek.max; }
    function show(t) {
      var d = length();
      seek.value = t;
      seek.style.setProperty('--p', (d ? Math.min(100, t / d * 100) : 0) + '%');
      now.textContent = clock(t);
      seek.setAttribute('aria-valuetext', clock(t) + ' of ' + clock(d));
    }
    function sync() {
      var playing = !audio.paused && !audio.ended;
      card.classList.toggle('is-playing', playing);
      label.textContent = playing ? 'Pause the interview' : 'Play the interview';
    }
    function toggle() {
      if (audio.paused || audio.ended) {
        var p = audio.play();
        if (p && typeof p.catch === 'function') p.catch(function () {});
      } else {
        audio.pause();
      }
      sync();   // the play and pause events arrive a moment later; show the change straight away
    }
    function skipTo() { audio.currentTime = +seek.value; show(+seek.value); }
    audio.controls = false;
    bar.hidden = false;
    card.classList.add('has-player');
    btn.addEventListener('click', toggle);
    if (photo) photo.addEventListener('click', toggle);
    seek.addEventListener('input', function () { dragging = true; skipTo(); });
    seek.addEventListener('change', function () { dragging = false; skipTo(); });
    seek.addEventListener('blur', function () { dragging = false; });
    audio.addEventListener('timeupdate', function () { if (!dragging) show(audio.currentTime); });
    audio.addEventListener('loadedmetadata', function () { seek.max = length(); end.textContent = clock(length()); show(audio.currentTime); });
    ['play', 'pause', 'ended'].forEach(function (type) { audio.addEventListener(type, sync); });
    sync();
    show(0);
  });

  /* ── Watch (Impact): clips as cards in the same format as the radio clip. The picture, or the button under the
        title, starts the video where the picture was. After that the bar follows the video and works it, through
        the messages YouTube's player sends and accepts when it is embedded with enablejsapi=1 (the same ones its
        IFrame API uses, so nothing is loaded from YouTube until a video is played). If the player never answers,
        the bar steps aside and YouTube's own controls are used. Without this script the picture is a link. ── */
  document.querySelectorAll('[data-watch]').forEach(function (card) {
    var photo = card.querySelector('.watch-photo'), bar = card.querySelector('.player');
    if (!photo || !bar || !photo.dataset.src) return;
    var btn = bar.querySelector('.player-toggle'), label = btn.querySelector('[data-label]'), seek = bar.querySelector('.player-seek'),
        now = bar.querySelector('[data-current]'), end = bar.querySelector('[data-duration]'),
        youtube = card.dataset.kind === 'youtube', noun = card.dataset.noun || 'interview', frame = null, origin = '', heard = false, asking = null, ticker = null,
        state = null, want = null, wantAt = 0, dur = 0, base = 0, baseAt = 0, dragging = false;
    function clock(s) { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }
    /* After a click the bar shows the new state at once; the player confirms a moment later. If it has not
       confirmed after 4 seconds (a phone that will not start a video by itself), the bar shows what it last said. */
    function playing() {
      if (want && heard && Date.now() - wantAt > 4000) want = null;
      if (want) return want === 'play';
      return state === 1 || state === 3;           // 1 playing, 3 loading; 2 paused, 0 ended, -1 and 5 not started
    }
    function position() { var t = base + (state === 1 ? (Date.now() - baseAt) / 1000 : 0); return dur ? Math.min(t, dur) : t; }
    function show() {
      if (dragging) return;
      var t = position();
      seek.value = t;
      seek.style.setProperty('--p', (dur ? Math.min(100, t / dur * 100) : 0) + '%');
      now.textContent = clock(t);
      seek.setAttribute('aria-valuetext', dur ? clock(t) + ' of ' + clock(dur) : clock(t));
    }
    function sync() {
      var on = playing();
      card.classList.toggle('is-playing', on);
      label.textContent = (on ? 'Pause the ' : 'Play the ') + noun;
      if (on && !ticker) ticker = setInterval(sync, 250);
      else if (!on && ticker) { clearInterval(ticker); ticker = null; }
      show();
    }
    function post(msg) { if (frame && frame.contentWindow) frame.contentWindow.postMessage(JSON.stringify(msg), origin); }
    function command(func, args) { post({ event: 'command', func: func, args: args || [], id: 1, channel: 'widget' }); }
    function report(s) {
      base = position(); baseAt = Date.now();
      state = s;
      if (s === 0 && dur) base = dur;
      if ((want === 'play' && (s === 1 || s === 3)) || (want === 'pause' && s !== 1 && s !== 3)) want = null;
      sync();
    }
    function start() {
      var src = photo.dataset.src, tries = 0;
      if (youtube) { origin = new URL(src, location.href).origin; src += '&origin=' + encodeURIComponent(location.origin); }
      frame = document.createElement('iframe');
      frame.src = src;
      frame.title = photo.dataset.title || 'Video';
      frame.allow = 'autoplay; fullscreen; picture-in-picture; encrypted-media';
      frame.allowFullscreen = true;
      photo.textContent = '';
      photo.removeAttribute('aria-hidden');
      photo.appendChild(frame);
      want = 'play'; wantAt = Date.now();
      if (!youtube) { bar.hidden = true; return; }   // Vimeo: its own controls take over
      var hello = function () { post({ event: 'listening', id: 1, channel: 'widget' }); };
      asking = setInterval(function () { if (heard || ++tries > 75) clearInterval(asking); else hello(); }, 400);
      frame.addEventListener('load', hello);
      setTimeout(function () { if (!heard) { bar.hidden = true; want = null; sync(); } }, 8000);   // steps aside, and stops its clock
      sync();
    }
    function toggle(e) {
      if (e) e.preventDefault();
      if (!frame) { start(); return; }
      if (playing()) { want = 'pause'; command('pauseVideo'); } else { want = 'play'; command('playVideo'); }
      wantAt = Date.now();
      sync();
    }
    window.addEventListener('message', function (e) {
      if (!frame || e.source !== frame.contentWindow) return;
      var d = e.data;
      if (typeof d === 'string') { try { d = JSON.parse(d); } catch (err) { return; } }
      if (!d || typeof d !== 'object') return;
      if (!heard) { heard = true; bar.hidden = false; }
      var info = d.info;
      if (d.event === 'onStateChange' && typeof info === 'number') { report(info); return; }
      if (!info || typeof info !== 'object') return;
      if (typeof info.duration === 'number' && info.duration > 0 && info.duration !== dur) {
        dur = info.duration; seek.max = dur; seek.disabled = false; end.textContent = clock(dur);
      }
      if (typeof info.currentTime === 'number') { base = info.currentTime; baseAt = Date.now(); }
      if (typeof info.playerState === 'number') report(info.playerState); else sync();
    });
    photo.removeAttribute('href');
    photo.removeAttribute('target');
    photo.removeAttribute('rel');
    photo.setAttribute('aria-hidden', 'true');       // the button under the title is the control; the picture is a larger place to click
    var hint = photo.querySelector('[data-hint]');
    if (hint) hint.parentNode.removeChild(hint);
    photo.addEventListener('click', function (e) { e.preventDefault(); if (!frame) start(); });
    btn.addEventListener('click', toggle);
    seek.addEventListener('input', function () {
      dragging = true;
      var v = +seek.value;
      now.textContent = clock(v);
      seek.style.setProperty('--p', (dur ? Math.min(100, v / dur * 100) : 0) + '%');
    });
    seek.addEventListener('change', function () { dragging = false; base = +seek.value; baseAt = Date.now(); command('seekTo', [base, true]); show(); });
    seek.addEventListener('blur', function () { dragging = false; });
    /* Chapter buttons (the Media film): before the film has started they start it in the card at that second; after the
       player has answered they seek and play; if it was started but never answered, the frame is loaded again at that second. */
    var chapters = card.querySelector('.chapters');
    function srcAt(sec) {
      var u = photo.dataset.src;
      return /([?&])start=\d+/.test(u) ? u.replace(/([?&])start=\d+/, '$1start=' + sec) : u + (u.indexOf('?') < 0 ? '?' : '&') + 'start=' + sec;
    }
    function jump(sec) {
      if (!frame) { photo.dataset.src = srcAt(sec); start(); return; }
      if (heard) {
        base = sec; baseAt = Date.now(); want = 'play'; wantAt = Date.now();
        command('seekTo', [sec, true]); command('playVideo');
        sync();
        return;
      }
      var src = srcAt(sec);
      if (youtube) src += '&origin=' + encodeURIComponent(location.origin);
      base = sec; baseAt = Date.now(); want = 'play'; wantAt = Date.now();
      frame.src = src;
      sync();
    }
    if (chapters) {
      chapters.querySelectorAll('button[data-seek]').forEach(function (b) {
        b.addEventListener('click', function () { jump(+b.dataset.seek || 0); });
      });
      chapters.hidden = false;
    }
    bar.hidden = false;
    card.classList.add('has-player');
    sync();
  });

  /* ── Media: filter the articles by strand (All, Sustainability, Safety, Inclusivity). ?strand=inclusivity chooses one on arrival. ── */
  document.querySelectorAll('.strand-filter').forEach(function (group) {
    var buttons = group.querySelectorAll('button[data-strand-filter]'), items = document.querySelectorAll('#articles li[data-strand]');
    function choose(strand) {
      buttons.forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.strandFilter === strand ? 'true' : 'false'); });
      items.forEach(function (li) { li.hidden = strand !== 'all' && li.dataset.strand !== strand; });
    }
    buttons.forEach(function (b) { b.addEventListener('click', function () { choose(b.dataset.strandFilter); }); });
    var m = /[?&]strand=([a-z]+)/i.exec(location.search), want = m ? m[1].toLowerCase() : 'all';
    choose(Array.prototype.some.call(buttons, function (b) { return b.dataset.strandFilter === want; }) ? want : 'all');
    group.hidden = false;
  });

  /* ── Current year in the footer ── */
  document.querySelectorAll('[data-year]').forEach(function (el) { el.textContent = new Date().getFullYear(); });
})();
