// Grandpa website: theme switch, scroll reveals,
// the orb walk-through and the small hover effects.
(function () {
  "use strict";
  var root = document.documentElement;
  var still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- animated mark (header, footer, download, Trident) ----------
  var MARK = "M156.6,925.8C155.5,920.6 154.0,885.0 154.0,863.0C154.0,695.4 212.7,547.0 333.9,408.0C349.9,389.7 388.9,350.4 408.0,333.4C480.8,268.6 566.1,211.8 661.5,164.5C722.9,134.1 790.0,106.9 851.2,87.6C870.7,81.5 877.0,80.1 877.0,81.9C877.0,82.6 873.0,88.4 868.2,94.8C818.4,160.7 774.4,245.0 747.0,327.0C713.1,428.6 704.0,525.3 719.5,619.2C726.9,664.2 743.2,717.2 763.0,761.0C785.7,811.0 812.6,854.6 852.4,905.4C857.2,911.5 857.8,913.0 855.9,913.0C853.4,913.0 819.2,897.1 788.0,881.6C675.6,825.5 589.8,765.2 514.0,689.1C489.2,664.3 459.0,630.8 459.0,628.2C459.0,627.0 460.8,626.9 469.8,627.5C519.2,630.7 564.1,645.0 609.4,672.0C637.5,688.8 669.4,713.0 692.4,734.9C697.4,739.7 692.3,731.6 654.2,674.5C610.1,608.4 564.2,539.9 537.5,500.5C521.2,476.4 519.0,472.5 519.0,467.5C519.0,458.0 555.3,395.8 605.0,320.0C615.3,304.3 624.1,290.8 624.5,290.0C626.8,286.1 596.7,313.5 581.0,329.6C548.6,362.9 524.0,394.2 499.0,433.9C494.3,441.3 488.8,449.0 486.8,451.0C484.2,453.6 478.3,456.8 466.8,461.9C421.2,482.3 384.5,504.2 353.5,529.5C308.8,566.1 274.1,609.5 244.9,665.6C241.1,672.9 238.0,679.2 238.0,679.5C238.0,679.9 241.8,674.9 246.5,668.5C263.9,644.7 282.2,623.7 302.7,603.9C343.8,564.3 389.2,533.5 443.8,508.1C458.9,501.0 482.2,491.2 487.6,489.6C490.1,488.9 493.0,492.6 520.5,531.5C528.7,543.0 545.2,566.3 557.1,583.2C589.1,628.4 588.9,628.0 585.6,628.0C584.9,628.0 581.4,626.7 577.9,625.1C568.4,620.8 550.8,615.4 536.9,612.4C521.6,609.2 492.9,608.0 477.3,609.9C427.4,616.1 375.3,642.1 322.0,687.4C290.2,714.4 253.5,756.4 227.0,796.0C205.7,827.7 180.4,875.3 166.3,910.0C162.4,919.6 158.7,927.6 158.1,927.8C157.5,928.0 156.8,927.1 156.6,925.8Z";
  var SVGNS = "http://www.w3.org/2000/svg";
  document.querySelectorAll("[data-mark]").forEach(function (host, n) {
    var svg = document.createElementNS(SVGNS, "svg");
    svg.setAttribute("viewBox", "70 61 886 886");
    svg.setAttribute("aria-hidden", "true");
    var defs = document.createElementNS(SVGNS, "defs");
    function grad(id, stops, x1, x2, user) {
      var g = document.createElementNS(SVGNS, "linearGradient");
      g.id = id;
      if (user) { g.setAttribute("gradientUnits", "userSpaceOnUse"); g.setAttribute("x1", x1); g.setAttribute("y1", "0"); g.setAttribute("x2", x2); g.setAttribute("y2", "0"); }
      else { g.setAttribute("x1", "0"); g.setAttribute("y1", "1"); g.setAttribute("x2", "1"); g.setAttribute("y2", "0"); }
      stops.forEach(function (st) {
        var s = document.createElementNS(SVGNS, "stop");
        s.setAttribute("offset", st[0]); s.setAttribute("stop-color", st[1]);
        if (st[2] != null) s.setAttribute("stop-opacity", st[2]);
        g.appendChild(s);
      });
      return g;
    }
    var gold = grad("gpg" + n, [["0", "#9C7A3C"], [".55", "#C9A55E"], ["1", "#E2C687"]]);
    var shine = grad("gps" + n, [["0", "#fff", 0], [".5", "#fff", 0.75], ["1", "#fff", 0]], "-400", "-100", true);
    if (!still) {
      [["x1", "-400;1100"], ["x2", "-100;1400"]].forEach(function (a) {
        var an = document.createElementNS(SVGNS, "animate");
        an.setAttribute("attributeName", a[0]); an.setAttribute("values", a[1]);
        an.setAttribute("dur", "4.5s"); an.setAttribute("begin", (2 + n * 0.4) + "s"); an.setAttribute("repeatCount", "indefinite");
        shine.appendChild(an);
      });
    }
    defs.append(gold, shine);
    svg.appendChild(defs);
    [["mark-fill", "fill", "url(#gpg" + n + ")"], ["mark-line", "stroke", "url(#gpg" + n + ")"], ["mark-shine", "fill", "url(#gps" + n + ")"]].forEach(function (p) {
      var path = document.createElementNS(SVGNS, "path");
      path.setAttribute("class", p[0]); path.setAttribute(p[1], p[2]); path.setAttribute("d", MARK);
      if (p[0] === "mark-line") path.setAttribute("pathLength", "1");
      svg.appendChild(path);
    });
    host.appendChild(svg);
  });

  // ---------- slow, smooth scrolling (Lenis, MIT) ----------
  if (!still && window.Lenis) {
    var lenis = new window.Lenis({ lerp: 0.07, wheelMultiplier: 0.8, smoothWheel: true, syncTouch: false, autoRaf: true });
    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest('a[href^="#"]');
      if (!a || e.button !== 0 || e.metaKey || e.ctrlKey) return;
      var t = document.getElementById(a.getAttribute("href").slice(1));
      if (!t) return;
      e.preventDefault();
      lenis.scrollTo(t, { offset: -76, duration: 1.4 });
      history.pushState(null, "", a.getAttribute("href"));
    }, true);
  }

  // ---------- theme ----------
  var themeBtn = document.getElementById("theme");
  function setThemeLabel() {
    themeBtn.setAttribute("aria-label", root.dataset.theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = root.dataset.theme === "dark" ? "#0a0b10" : "#f4f5f7";
  }
  themeBtn.addEventListener("click", function () {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("gp-theme", root.dataset.theme); } catch (e) {}
    setThemeLabel();
  });
  setThemeLabel();

  // ---------- header ----------
  var top = document.querySelector(".top");
  function onScroll() { top.classList.toggle("scrolled", window.scrollY > 10); }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // ---------- reveal on scroll ----------
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.12 });
    document.querySelectorAll("[data-reveal]").forEach(function (el) { io.observe(el); });

    // the nav item for the section in view
    var links = {};
    document.querySelectorAll(".nav a").forEach(function (a) { links[a.getAttribute("href").slice(1)] = a; });
    var navIo = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        var a = links[e.target.id];
        if (a) a.classList.toggle("here", e.isIntersecting);
      });
    }, { rootMargin: "-45% 0px -50% 0px" });
    Object.keys(links).forEach(function (id) { var s = document.getElementById(id); if (s) navIo.observe(s); });
  }

  // ---------- spotlight on cards ----------
  document.querySelectorAll(".glow").forEach(function (card) {
    card.addEventListener("pointermove", function (e) {
      var r = card.getBoundingClientRect();
      card.style.setProperty("--mx", (e.clientX - r.left) + "px");
      card.style.setProperty("--my", (e.clientY - r.top) + "px");
    });
  });

  // ---------- magnetic buttons ----------
  if (!still && matchMedia("(hover: hover)").matches) {
    document.querySelectorAll("[data-magnet]").forEach(function (b) {
      b.addEventListener("pointermove", function (e) {
        var r = b.getBoundingClientRect();
        var x = (e.clientX - r.left - r.width / 2) * 0.18;
        var y = (e.clientY - r.top - r.height / 2) * 0.3;
        b.style.transform = "translate(" + x + "px," + y + "px)";
      });
      b.addEventListener("pointerleave", function () { b.style.transform = ""; });
    });
  }

  // ---------- copy buttons ----------
  document.querySelectorAll("[data-copy]").forEach(function (b) {
    b.addEventListener("click", function () {
      var text = document.getElementById(b.dataset.copy).textContent;
      (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(function () {
        b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1600);
      }, function () { b.textContent = "Select and copy"; });
    });
  });

  // ---------- hero terminal: type the example chat once it is on screen ----------
  var term = document.getElementById("term");
  if (term && !still) {
    var lines = [].slice.call(term.querySelectorAll("[data-say]"));
    var texts = lines.map(function (l) { return l.innerHTML; });
    term.parentNode.classList.add("typing");
    var started = false;
    var go = function () {
      if (started) return;
      started = true;
      var i = 0;
      (function next() {
        if (i >= lines.length) return;
        var el = lines[i], html = texts[i], you = el.classList.contains("t-you");
        el.classList.add("shown");
        if (you) {
          // the user's line is typed letter by letter (plain text only)
          var plain = el.textContent, n = 0;
          el.textContent = "";
          (function key() {
            el.textContent = plain.slice(0, ++n);
            if (n < plain.length) setTimeout(key, 28 + Math.random() * 40);
            else { i++; setTimeout(next, 650); }
          })();
        } else {
          // Grandpa's reply streams in word by word, like the real app
          var words = html.split(" "), w = 0;
          el.innerHTML = "";
          (function word() {
            el.innerHTML = words.slice(0, ++w).join(" ");
            if (w < words.length) setTimeout(word, 45);
            else { i++; setTimeout(next, 1100); }
          })();
        }
      })();
    };
    if ("IntersectionObserver" in window) {
      var hio = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { setTimeout(go, 500); hio.disconnect(); } });
      hio.observe(term);
    } else go();
  }
  // ====================================================================
  // Trident-style motion (25 Dec). Everything here checks reduced motion.
  // ====================================================================
  var still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- night sky behind the hero (dark theme only) ----------
  // Three depths of stars drift up and twinkle, lean a little towards the
  // pointer, and a shooting star crosses every few seconds. The loop only
  // runs while the theme is dark, the hero is on screen and the tab is open.
  var sky = document.querySelector(".hero-sky");
  if (sky && sky.getContext) {
    var cx = sky.getContext("2d"), W = 0, H = 0, stars = [], meteors = [];
    var run = false, onScreen = true, nextMeteor = 0, px = 0, py = 0, tx = 0, ty = 0, last = 0;
    var isDark = function () { return document.documentElement.dataset.theme === "dark"; };
    var seed = function () {
      var n = Math.min(380, Math.round((W * H) / 4400));
      stars = [];
      for (var k = 0; k < n; k++) {
        var z = Math.random();
        stars.push({ x: Math.random() * W, y: Math.random() * H, z: z, r: 0.35 + z * 1.2, tw: Math.random() * 6.28, sp: 0.6 + Math.random() * 1.6 });
      }
    };
    var size = function () {
      var r = sky.getBoundingClientRect(), d = Math.min(window.devicePixelRatio || 1, 2);
      W = Math.max(1, r.width); H = Math.max(1, r.height);
      sky.width = Math.round(W * d); sky.height = Math.round(H * d);
      cx.setTransform(d, 0, 0, d, 0, 0);
      seed(); draw(performance.now(), 0);
    };
    var draw = function (now, dt) {
      cx.clearRect(0, 0, W, H);
      px += (tx - px) * 0.04; py += (ty - py) * 0.04;
      for (var k = 0; k < stars.length; k++) {
        var st = stars[k];
        if (!still) { st.y -= (0.02 + st.z * 0.08) * dt; if (st.y < -2) { st.y = H + 2; st.x = Math.random() * W; } }
        var tw = still ? 0.8 : 0.55 + 0.45 * Math.sin(now * 0.001 * st.sp + st.tw);
        cx.globalAlpha = (0.25 + st.z * 0.75) * tw;
        cx.fillStyle = st.z > 0.92 ? "#e2c687" : st.z > 0.84 ? "#b9a8f0" : "#ffffff";
        cx.beginPath(); cx.arc(st.x + px * st.z * 18, st.y + py * st.z * 12, st.r, 0, 6.2832); cx.fill();
      }
      cx.globalAlpha = 1;
      if (still) return;
      if (now > nextMeteor) {
        var left = Math.random() < 0.5, ang = (left ? 1 : -1) * (0.35 + Math.random() * 0.35), sp = 9 + Math.random() * 7;
        meteors.push({ x: left ? Math.random() * W * 0.6 : W * 0.4 + Math.random() * W * 0.6, y: -20 + Math.random() * H * 0.35,
          vx: Math.sin(ang) * sp, vy: Math.cos(Math.abs(ang)) * sp * 0.55, life: 0, max: 55 + Math.random() * 35, len: 90 + Math.random() * 110 });
        nextMeteor = now + 2400 + Math.random() * 4200;
      }
      for (var m = meteors.length - 1; m >= 0; m--) {
        var me = meteors[m];
        me.life += dt; me.x += me.vx * dt; me.y += me.vy * dt;
        var t = me.life / me.max;
        if (t >= 1) { meteors.splice(m, 1); continue; }
        var a = Math.sin(t * Math.PI), sl = Math.hypot(me.vx, me.vy) || 1;
        var ex = me.x - (me.vx / sl) * me.len, ey = me.y - (me.vy / sl) * me.len;
        var g = cx.createLinearGradient(me.x, me.y, ex, ey);
        g.addColorStop(0, "rgba(255,255,255," + 0.9 * a + ")");
        g.addColorStop(0.3, "rgba(226,198,135," + 0.45 * a + ")");
        g.addColorStop(1, "rgba(139,108,240,0)");
        cx.strokeStyle = g; cx.lineWidth = 1.4; cx.lineCap = "round";
        cx.beginPath(); cx.moveTo(me.x, me.y); cx.lineTo(ex, ey); cx.stroke();
      }
    };
    var loop = function (now) {
      if (!run) return;
      var dt = last ? Math.min(3, (now - last) / 16.67) : 1;
      last = now; draw(now, dt); requestAnimationFrame(loop);
    };
    var sync = function () {
      var want = isDark() && onScreen && !document.hidden && !still;
      if (want && !run) { run = true; last = 0; requestAnimationFrame(loop); }
      if (!want) run = false;
      if (!want && isDark()) draw(performance.now(), 0);
    };
    window.addEventListener("resize", size);
    document.addEventListener("visibilitychange", sync);
    new MutationObserver(sync).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    if ("IntersectionObserver" in window) new IntersectionObserver(function (es) { onScreen = es[0].isIntersecting; sync(); }).observe(sky);
    window.addEventListener("pointermove", function (e) { tx = e.clientX / window.innerWidth - 0.5; ty = e.clientY / window.innerHeight - 0.5; }, { passive: true });
    size(); sync();
  }

  // ---------- the hero line that changes every few seconds ----------
  document.querySelectorAll("[data-swap]").forEach(function (box) {
    var words = Array.prototype.slice.call(box.children);
    if (still || words.length < 2) return;
    var n = 0;
    setInterval(function () {
      words[n].classList.remove("on");
      n = (n + 1) % words.length;
      words[n].classList.add("on");
    }, 2800);
  });

  // ---------- numbers count up when they come into view ----------
  var counters = document.querySelectorAll("[data-count]");
  var countUp = function (el) {
    var target = Number(el.dataset.count || "0"), pre = el.dataset.prefix || "";
    if (still || !target) { el.textContent = pre + target; return; }
    var t0 = performance.now();
    (function tick(now) {
      var t = Math.min(1, (now - t0) / 1400), e = 1 - Math.pow(1 - t, 3);
      el.textContent = pre + Math.round(target * e);
      if (t < 1) requestAnimationFrame(tick);
    })(t0);
  };
  if ("IntersectionObserver" in window) {
    var cio = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { countUp(e.target); cio.unobserve(e.target); } });
    });
    counters.forEach(function (el) { cio.observe(el); });
  }

  // ---------- each interface card carries a faint, large copy of its icon ----------
  document.querySelectorAll(".ways .card").forEach(function (card) {
    var svg = card.querySelector(".way-ico svg");
    if (!svg) return;
    var art = document.createElement("span");
    art.className = "card-art"; art.setAttribute("aria-hidden", "true");
    art.appendChild(svg.cloneNode(true));
    card.appendChild(art);
  });
})();
