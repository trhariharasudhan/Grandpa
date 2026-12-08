// Grandpa website: theme switch, scroll reveals, the four-ways console,
// the orb walk-through, the character turntable and the small hover effects.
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

  // ---------- terminal typing ----------
  var term = document.getElementById("term");
  var script = [
    ["cmd", "grandpa do open notepad"],
    ["ok", "Opened Notepad."],
    ["cmd", "grandpa do remind me at 6 to call amma"],
    ["ok", "Reminder set for 6:00 pm."],
    ["cmd", "grandpa do delete the old downloads"],
    ["ask", "14 files, 2.1 GB. Move them to the Recycle Bin? (yes/no)"],
    ["cmd", "no"],
    ["dim", "Okay, nothing deleted."]
  ];
  var typing = null;
  function el(cls, text) { var s = document.createElement("span"); if (cls) s.className = cls; s.textContent = text; return s; }
  function runTerm() {
    clearTimeout(typing);
    term.replaceChildren();
    var caret = el("caret", "");
    var line = 0, ch = 0, current = null;
    function step() {
      if (line >= script.length) { term.append(el("p", "> "), caret); return; }
      var kind = script[line][0], text = script[line][1];
      if (kind !== "cmd") {
        term.append(el(kind, text + "\n"));
        line += 1; ch = 0;
        typing = setTimeout(step, 420);
        return;
      }
      if (ch === 0) { term.append(el("p", "> ")); current = el("", ""); term.append(current, caret); }
      current.textContent = text.slice(0, ch + 1);
      ch += 1;
      if (ch >= text.length) { caret.remove(); term.append(document.createTextNode("\n")); line += 1; ch = 0; typing = setTimeout(step, 380); }
      else typing = setTimeout(step, 28 + Math.random() * 40);
    }
    if (still) {
      script.forEach(function (l) { term.append(l[0] === "cmd" ? el("p", "> ") : "", el(l[0] === "cmd" ? "" : l[0], l[1] + "\n")); });
      return;
    }
    step();
  }

  // ---------- orb walk-through ----------
  var orb = document.getElementById("orb");
  var cap = document.getElementById("orbcap");
  var orbSteps = [
    ["idle", "3.6s", "Resting", ", press Ctrl+Alt+A"],
    ["listening", "0.75s", "Listening", ": “open notepad”"],
    ["thinking", "1s", "Thinking", ""],
    ["working", "1.1s", "Working", ": opening Notepad"],
    ["speaking", "0.45s", "Speaking", ": “Notepad is open.”"],
    ["done", "2.6s", "Done", ""]
  ];
  var orbTimer = null, orbAt = 0;
  function orbShow() {
    var s = orbSteps[orbAt];
    orb.className = "orb" + (s[0] === "working" ? " working" : "");
    orb.style.setProperty("--c", "var(--" + s[0] + ")");
    orb.style.setProperty("--period", s[1]);
    cap.style.setProperty("--c", "var(--" + s[0] + ")");
    var b = document.createElement("b"); b.textContent = s[2];
    cap.replaceChildren(b, document.createTextNode(s[3]));
    orbAt = (orbAt + 1) % orbSteps.length;
  }
  function runOrb() { clearInterval(orbTimer); orbAt = 0; orbShow(); if (!still) orbTimer = setInterval(orbShow, 1100); }

  // ---------- console tabs ----------
  var con = document.getElementById("console");
  var tabs = con.querySelectorAll("[data-tab]");
  var panes = con.querySelectorAll("[data-pane]");
  var names = ["grandpa", "Grandpa app", "orb", "grandpa avatar"];
  var times = [8200, 5200, 6800, 5200];
  var nameEl = document.getElementById("paneName");
  var at = 0, auto = !still, cycle = null;
  function show(i) {
    at = i;
    tabs.forEach(function (t, j) { t.setAttribute("aria-selected", j === i ? "true" : "false"); });
    panes.forEach(function (p, j) { p.classList.toggle("on", j === i); });
    nameEl.textContent = names[i];
    con.style.setProperty("--tab-time", times[i] + "ms");
    if (i === 0) runTerm();
    if (i === 2) runOrb(); else clearInterval(orbTimer);
    clearTimeout(cycle);
    if (auto) cycle = setTimeout(function () { show((at + 1) % tabs.length); }, times[i]);
  }
  tabs.forEach(function (t, j) {
    t.addEventListener("click", function () { auto = false; con.classList.add("paused"); show(j); });
  });
  if (still) con.classList.add("paused");
  show(0);

  // ---------- character turntable: a 360 sequence of real frames ----------
  // Drag (or arrow keys) to turn him; on his own he turns slowly. Frames load
  // only when the section comes near.
  var tt = document.getElementById("turntable");
  var frameImg = document.getElementById("frame");
  var count = parseInt(tt.dataset.frames || "1", 10);
  var frames = [], loaded = false, pos = 0, vel = 0, dragging = false, lastX = 0, lastT = 0, idleAt = 0;
  function src(i) { return "character/turn/" + (i < 10 ? "0" : "") + i + ".webp"; }
  function load() {
    if (loaded) return;
    loaded = true;
    for (var i = 0; i < count; i++) { var im = new Image(); im.decoding = "async"; im.src = src(i); frames.push(im); }
  }
  function draw() {
    var i = ((Math.round(pos) % count) + count) % count;
    var im = frames[i];
    if (im && im.complete && im.naturalWidth && frameImg.src !== im.src) frameImg.src = im.src;
  }
  function tick(t) {
    if (!dragging) {
      if (Math.abs(vel) > 0.02) { pos += vel; vel *= 0.94; }
      else if (!still && t - idleAt > 1800) pos += 0.16;
      draw();
    }
    requestAnimationFrame(tick);
  }
  if ("IntersectionObserver" in window) {
    var tio = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { load(); tio.disconnect(); } }, { rootMargin: "500px" });
    tio.observe(tt);
  } else load();
  tt.addEventListener("pointerdown", function (e) {
    load(); dragging = true; vel = 0; lastX = e.clientX; lastT = performance.now();
    tt.classList.add("dragging", "used"); tt.setPointerCapture(e.pointerId);
  });
  tt.addEventListener("pointermove", function (e) {
    if (!dragging) return;
    var now = performance.now(), step = -(e.clientX - lastX) / 7;
    pos += step; vel = step / Math.max(1, (now - lastT) / 16); lastX = e.clientX; lastT = now;
    draw();
  });
  function end() {
    if (!dragging) return;
    dragging = false; idleAt = performance.now(); tt.classList.remove("dragging");
    vel = Math.max(-3, Math.min(3, vel));
  }
  tt.addEventListener("pointerup", end);
  tt.addEventListener("pointercancel", end);
  tt.addEventListener("keydown", function (e) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault(); load(); tt.classList.add("used"); idleAt = performance.now();
    pos += e.key === "ArrowRight" ? 3 : -3; draw();
  });
  requestAnimationFrame(tick);
})();
