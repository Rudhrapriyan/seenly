// Scroll motion for the public pages. Skipped entirely for reduced-motion users; without JS everything is simply visible.
(function () {
  var header = document.querySelector('.site-top');
  var onScroll = function () { if (header) header.classList.toggle('scrolled', window.scrollY > 8); };
  window.addEventListener('scroll', onScroll, {passive: true}); onScroll();

  if (!('IntersectionObserver' in window) || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  document.documentElement.classList.add('motion');

  document.querySelectorAll('[data-stagger]').forEach(function (group) {
    Array.prototype.forEach.call(group.children, function (el, i) { el.classList.add('reveal'); el.style.setProperty('--i', i); });
  });
  document.querySelectorAll('.seats i').forEach(function (el, i) { el.style.setProperty('--i', i); });

  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
  }, {threshold: 0.2, rootMargin: '0px 0px -40px 0px'});
  document.querySelectorAll('.reveal, .clock, .seats').forEach(function (el) { io.observe(el); });

  // Pinned sections: 0..1 progress of scrolling through a tall track, repainted once per frame.
  var pinned = [];
  var progress = function (track) {
    var r = track.getBoundingClientRect(), room = r.height - innerHeight;
    return Math.min(1, Math.max(0, -r.top / (room > 0 ? room : 1)));
  };

  // Home growth section: scrubs weeks 1-12.
  var growth = document.querySelector('[data-growth]');
  if (growth) {
    var gtrack = growth.querySelector('.growth-track'), week = growth.querySelector('.gweek');
    var nums = growth.querySelectorAll('[data-to]'), notes = growth.querySelectorAll('[data-at]');
    var fmt = new Intl.NumberFormat('en-IN');
    pinned.push(function () {
      var p = progress(gtrack);
      var ease = p * p * (1.6 - .6 * p); // ponytail: slow start, steeper finish, like compounding reach
      growth.style.setProperty('--p', p);
      week.textContent = 'Week ' + Math.max(1, Math.round(p * 12));
      nums.forEach(function (n) { n.textContent = fmt.format(Math.round(n.dataset.to * ease)); });
      notes.forEach(function (n) { n.classList.toggle('on', p >= +n.dataset.at); });
    });
  }

  // Home "How it works", modelled on serko.ai's disruption section. Scroll sets a target time across five
  // phases and the shown time eases toward it, so the motion glides instead of snapping to the scrollbar:
  // 0 the front card's button glows · 1 panel grows to full screen, the stack fans out into a post calendar
  // 2 the row slides to one post · 3 that post zooms in and gets approved · 4 it becomes a live-stats pill.
  var story = document.querySelector('[data-story]');
  if (story) (function () {
    var PH = [.6, 1.4, 1, 1.1, 1.8], START = [0], TOTAL = 0;
    PH.forEach(function (d) { TOTAL += d; START.push(TOTAL); });
    var TOPICS = ['Internship wrap-up', 'First open-source PR', 'Placement prep', 'Club fest recap', 'Campus bus app', 'Paper accepted', 'Team project demo', 'AWS certificate', 'Mentoring juniors'];
    var DATES = ['Mon 3 Nov', 'Wed 5 Nov', 'Fri 7 Nov', 'Mon 10 Nov', 'Wed 12 Nov', 'Fri 14 Nov', 'Mon 17 Nov', 'Wed 19 Nov', 'Fri 21 Nov'];
    var FRONT = 2, FOCUS = 4, SHIFT = FOCUS - FRONT, BARS = [1.2, 1.5, 1.4, 2, 2.4, 2.2, 3, 3.6, 3.4, 4.4, 5.2, 6];
    var PILL_RATIO = 5.2;
    var LOGO = document.querySelector('.site-top .logo .mark');

    var clamp = function (x) { return x < 0 ? 0 : x > 1 ? 1 : x; };
    var lerp = function (a, b, t) { return a + (b - a) * t; };
    var inOut = function (x) { return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
    var out = function (x) { return 1 - Math.pow(1 - x, 3); };
    var seg = function (x, a, b, ease) { return (ease || inOut)(clamp((x - a) / (b - a))); };

    var pin = story.querySelector('.story-pin'), head = story.querySelector('.story-head');
    var slot = story.querySelector('.story-slot'), panel = story.querySelector('.story-panel');
    var titleA = story.querySelector('.story-title.a'), titleB = story.querySelector('.story-title.b');
    var track = story.querySelector('.story-track'), siteTop = document.querySelector('.site-top');

    var cards = TOPICS.map(function (topic, i) {
      var el = document.createElement('div');
      el.className = 's-card';
      el.innerHTML = '<div class="s-top"><span class="s-av">AR</span><span class="s-date">' + DATES[i] + '</span></div>' +
        '<div class="s-mid"><div class="s-kicker">Post about</div><div class="s-topic">' + topic + '</div><i></i><i></i><i></i></div>' +
        '<div class="s-btn">Approve</div>';
      track.appendChild(el);
      var c = {i: i, el: el, kids: Array.prototype.slice.call(el.children), btn: el.querySelector('.s-btn')};
      var badge = function (cls, text) { var b = document.createElement('div'); b.className = 's-badge ' + cls; b.textContent = text; el.appendChild(b); return b; };
      if (i === FRONT) {
        badge('wait', 'Needs your OK');
        c.btn.classList.add('soft');
        c.ring = document.createElement('span'); c.ring.className = 's-ring'; c.btn.appendChild(c.ring);
      }
      if (i === FRONT + 1) c.hint = badge('wait', 'Draft');
      if (i === FOCUS) {
        c.badge = badge('go', 'Scheduled');
        c.pill = document.createElement('div');
        c.pill.className = 's-pill';
        c.pill.innerHTML = '<span class="s-logo"></span><span class="s-bars">' + BARS.map(function () { return '<i></i>'; }).join('') +
          '</span><span class="s-stat"><b>0</b><span>impressions</span></span>' +
          '<span class="s-up"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7M9 7h8v8"/></svg></span>';
        if (LOGO) c.pill.firstChild.appendChild(LOGO.cloneNode(true)); // the same mark as the header
        el.appendChild(c.pill);
        c.pillKids = Array.prototype.slice.call(c.pill.children);
        c.bars = c.pill.querySelectorAll('.s-bars i');
        c.count = c.pill.querySelector('.s-stat b');
      }
      return c;
    });

    var geo, play = 0, last = 0, drawn = false, fmt = new Intl.NumberFormat('en-IN');
    var measure = function () {
      var vh = document.documentElement.clientHeight, W = pin.clientWidth;
      pin.style.top = '0px'; pin.style.height = '';
      var pr = pin.getBoundingClientRect(), sr = slot.getBoundingClientRect();
      // ponytail: like serko, pin a little above the top when the panel would otherwise sit below the fold
      var offset = Math.max(0, Math.round(sr.bottom - pr.top + 24 - vh));
      pin.style.top = -offset + 'px'; pin.style.height = vh + offset + 'px';
      var gutter = W < 768 ? 16 : 32, topBar = siteTop ? siteTop.offsetHeight : 0;
      var sw = Math.min(sr.width - 2 * gutter, 1056), w = Math.min(240, sw * .62);
      geo = {
        w: w, h: w * 1.22, gap: Math.max(14, w * .09), offset: offset, hold: .7 * vh,
        small: {x: (W - sw) / 2, y: sr.top - pr.top, w: sw, h: sr.height, r: 28},
        full: {x: 12, y: offset + topBar + 8, w: W - 24, h: vh - topBar - 20, r: 32}
      };
      story.style.height = vh + offset + PH.length * geo.hold + .5 * vh + 'px';
      drawn = false;
    };

    var render = function (t, now) {
      var A = PH.map(function (d, i) { return clamp((t - START[i]) / d); });
      var g = geo, w = g.w, h = g.h, step = w + g.gap, s = g.small, f = g.full;

      var u = seg(A[1], .05, .6), pw = lerp(s.w, f.w, u), ph = lerp(s.h, f.h, u);
      Object.assign(panel.style, {left: lerp(s.x, f.x, u) + 'px', top: lerp(s.y, f.y, u) + 'px', width: pw + 'px', height: ph + 'px', borderRadius: lerp(s.r, f.r, u) + 'px'});
      var hf = seg(A[1], 0, .45);
      head.style.opacity = 1 - hf; head.style.transform = 'translateY(' + -40 * hf + 'px)';

      var fadeA = seg(A[4], 0, .3), inB = seg(A[4], .45, .8);
      titleA.style.opacity = 1 - fadeA; titleA.style.transform = 'translateY(' + -12 * fadeA + 'px)';
      titleB.style.opacity = inB; titleB.style.transform = 'translateY(' + 12 * (1 - inB) + 'px)';
      // title + cards sit as one block: near the top of the small panel, centred in the full one
      var titleH = Math.max(titleA.offsetHeight, titleB.offsetHeight), gapT = 28 + .16 * h; // room for the zoomed card
      var top = lerp(36, Math.max(24, (ph - titleH - gapT - h) / 2), u);
      titleA.style.top = titleB.style.top = top + 'px';
      track.style.left = pw / 2 + 'px';
      track.style.top = top + titleH + gapT + h / 2 + 'px';

      var slide = seg(A[2], 0, 1), zoom = seg(A[3], .25, .85, out), unzoom = seg(A[4], 0, .3);
      var pillW = Math.min(Math.max(64, w * .46) * PILL_RATIO, pw - 40), pillH = pillW / PILL_RATIO;
      var shrink = seg(A[4], .18, .5), morph = seg(A[4], .46, .72);

      cards.forEach(function (c) {
        var v = c.i - FRONT, o = c.i - FOCUS, st = c.el.style;
        var x = 0, y = 0, rot = 0, scale = 1, op = 0, z = 5, cw = w, chh = h, radius = '', kids = 1;
        if (v === 0) { op = 1; z = 20; } else if (v === 1) { x = 16; y = -10; rot = 6; op = .5; z = 19; }
        var av = Math.abs(v), fan = seg(A[1], .3 + .045 * av, .85 + .03 * av);
        x = lerp(x, v * step, fan); y = lerp(y, 0, fan); rot = lerp(rot, 0, fan);
        op = lerp(op, 1, seg(A[1], .3 + .045 * av, .6 + .045 * av));
        if (fan > .5 && v !== 0) z = 10;
        if (c.hint) c.hint.style.opacity = 1 - fan;
        x -= SHIFT * step * slide;
        if (o !== 0) {
          x += Math.sign(o) * step * .2 * zoom * (1 - unzoom);
          var drop = seg(A[4], .05 + .035 * Math.abs(o), .45 + .035 * Math.abs(o));
          op *= 1 - drop; y += 40 * drop;
        } else {
          if (A[2] > 0) z = 30;
          scale = 1 + .28 * zoom * (1 - unzoom); rot += -4 * zoom * (1 - unzoom);
          kids = 1 - seg(A[4], 0, .22);
          cw = lerp(lerp(w, w * .9, shrink), pillW, morph); chh = lerp(h, pillH, shrink);
          radius = shrink > 0 ? lerp(16, pillH / 2, shrink) + 'px' : '';
          c.btn.classList.toggle('ok', A[3] > .3);
          c.btn.firstChild.textContent = A[3] > .3 ? 'Approved' : 'Approve';
          c.badge.style.opacity = seg(A[3], .45, .9) * kids;
          Object.assign(c.pill.style, {fontSize: pillH / 102 * 10 + 'px', width: pillW + 'px', height: pillH + 'px', opacity: morph > .999 ? 1 : 0});
          c.pillKids.forEach(function (k, i) {
            var p = seg(A[4], .72 + .05 * i, .85 + .05 * i, out);
            k.style.opacity = p; k.style.transform = 'scale(' + lerp(.6, 1, p) + ')';
          });
          var grow = seg(A[4], .8, 1);
          c.bars.forEach(function (b, i) {
            var wobble = .85 + .15 * Math.sin(now / 300 + i * .8);
            b.style.height = Math.max(.4, BARS[i] * grow * (grow >= 1 ? wobble : 1)) + 'em';
          });
          c.count.textContent = fmt.format(Math.round(2340 * grow));
        }
        if (v === 0) {
          var glass = seg(A[1], .7, 1);
          st.backgroundColor = 'rgba(255,255,255,' + lerp(1, .6, glass) + ')';
          c.ring.style.opacity = .5 * seg(A[0], 0, 1, out) * (1 - seg(A[1], .4, .8));
        }
        st.width = cw + 'px'; st.height = chh + 'px'; st.borderRadius = radius; st.zIndex = z;
        st.overflow = radius ? 'hidden' : '';
        st.transform = 'translate(' + (x - cw / 2) + 'px,' + (y - chh / 2) + 'px) rotate(' + rot + 'deg) scale(' + scale + ')';
        st.opacity = op; st.visibility = op < .002 ? 'hidden' : 'visible';
        c.kids.forEach(function (k) { k.style.opacity = kids; });
      });
    };

    var running = false;
    var frame = function (now) {
      var dt = last ? Math.min(.05, (now - last) / 1000) : 0;
      last = now;
      var r = story.getBoundingClientRect();
      var target = TOTAL * clamp(-(r.top + geo.offset) / (PH.length * geo.hold));
      var next = play + (target - play) * (1 - Math.exp(-10 * dt));
      if (Math.abs(target - next) < .001) next = target;
      var moved = next !== play;
      play = next;
      var onScreen = r.bottom > -50 && r.top < innerHeight + 50;
      // the pill's bars keep breathing at the end, so keep drawing while it's on screen
      if (onScreen && (moved || !drawn || play >= TOTAL - .2)) { render(play, now); drawn = true; }
      // Off screen and settled: stop instead of running at 60fps for the whole visit; the next scroll wakes it.
      if (onScreen || moved) requestAnimationFrame(frame); else { running = false; last = 0; }
    };
    var wake = function () { if (!running) { running = true; requestAnimationFrame(frame); } };
    window.addEventListener('scroll', wake, {passive: true});
    window.addEventListener('resize', measure);
    window.addEventListener('load', measure, {once: true});
    measure();
    wake();
  })();

  if (pinned.length) {
    var ticking = false;
    var paint = function () { ticking = false; pinned.forEach(function (f) { f(); }); };
    window.addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(paint); } }, {passive: true});
    window.addEventListener('resize', paint);
    paint();
  }

  // The hero's one moment: the example post gets approved, then shows as scheduled.
  var card = document.querySelector('.feedpost');
  if (card) {
    var btn = card.querySelector('.btn.go');
    setTimeout(function () { btn && btn.classList.add('pressing'); }, 1400);
    setTimeout(function () { btn && btn.classList.remove('pressing'); card.classList.add('approved'); }, 1650);
  }
})();

// How long each plan is on screen (and whether it was tapped), sent once when the page is left.
// Anonymous: a random visitor id in a cookie, joined to an enquiry only if that visitor writes in.
(function () {
  var rows = document.querySelectorAll('.lrow[data-plan]');
  if (!rows.length || !('IntersectionObserver' in window) || !navigator.sendBeacon || !window.crypto || !crypto.getRandomValues) return;
  if (!/(?:^|; )seenly_vid=[0-9a-f]{32}/.test(document.cookie)) {
    var id = Array.prototype.map.call(crypto.getRandomValues(new Uint8Array(16)), function (b) { return (b + 256).toString(16).slice(1); }).join('');
    document.cookie = 'seenly_vid=' + id + '; max-age=31536000; path=/; samesite=lax';
  }
  var seen = {}; // plan -> {ms, since, visible, tapped}
  var stat = function (p) { return seen[p] || (seen[p] = {ms: 0, since: 0, visible: false, tapped: false}); };
  var pause = function (s) { if (s.since) { s.ms += Date.now() - s.since; s.since = 0; } };
  var resume = function (s) { if (s.visible && !document.hidden && !s.since) s.since = Date.now(); };
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      var s = stat(e.target.dataset.plan);
      s.visible = e.isIntersecting;
      if (s.visible) resume(s); else pause(s);
    });
  }, {threshold: 0.6});
  rows.forEach(function (r) {
    io.observe(r);
    r.addEventListener('click', function () { stat(r.dataset.plan).tapped = true; });
  });
  var send = function () {
    var body = new URLSearchParams();
    body.append('page', location.pathname);
    Object.keys(seen).forEach(function (p) {
      var s = seen[p];
      pause(s);
      var secs = Math.round(s.ms / 1000);
      if (secs >= 5 || s.tapped) body.append('v', p + ':' + secs + ':' + (s.tapped ? 1 : 0));
      s.ms = 0; s.tapped = false; // sent: start counting afresh if they come back to the tab
    });
    if (body.has('v')) navigator.sendBeacon('/api/t', body);
  };
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) send(); else Object.keys(seen).forEach(function (p) { resume(seen[p]); });
  });
  addEventListener('pagehide', send);
})();
