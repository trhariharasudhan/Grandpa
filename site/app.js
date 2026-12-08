// Grandpa website: theme switch, scroll reveals, the four-ways console,
// the orb walk-through, the character turntable and the small hover effects.
(function () {
  "use strict";
  var root = document.documentElement;
  var still = matchMedia("(prefers-reduced-motion: reduce)").matches;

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

  // ---------- character turntable ----------
  // Frames go round the character in order (front, front-right, right, ...).
  // With one picture it tilts instead, until the turnaround pictures land.
  var tt = document.getElementById("turntable");
  var frame = document.getElementById("frame");
  var frames = [];
  try { frames = JSON.parse(tt.dataset.frames || "[]"); } catch (e) {}
  frames.slice(1).forEach(function (src) { var im = new Image(); im.src = src; });
  var pos = 0, startX = 0, startPos = 0, dragging = false, spin = null;
  var many = frames.length > 1;
  function render() {
    if (many) {
      var n = frames.length;
      var idx = ((Math.round(pos) % n) + n) % n;
      if (frame.getAttribute("src") !== frames[idx]) frame.src = frames[idx];
    } else {
      frame.style.setProperty("--ry", Math.max(-22, Math.min(22, pos)) + "deg");
    }
  }
  function release() {
    if (!many) { pos = 0; render(); }
  }
  tt.addEventListener("pointerdown", function (e) {
    dragging = true; startX = e.clientX; startPos = pos;
    tt.classList.add("dragging", "used"); tt.setPointerCapture(e.pointerId);
    clearInterval(spin);
  });
  tt.addEventListener("pointermove", function (e) {
    if (!dragging) return;
    var dx = e.clientX - startX;
    pos = startPos + (many ? dx / 40 : dx / 6);
    render();
  });
  function end() { if (!dragging) return; dragging = false; tt.classList.remove("dragging"); release(); }
  tt.addEventListener("pointerup", end);
  tt.addEventListener("pointercancel", end);
  tt.addEventListener("keydown", function (e) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault(); tt.classList.add("used");
    pos += (e.key === "ArrowRight" ? 1 : -1) * (many ? 1 : 10);
    render();
    if (!many) setTimeout(release, 500);
  });
  if (many && !still) spin = setInterval(function () { pos += 1; render(); }, 220);
})();
