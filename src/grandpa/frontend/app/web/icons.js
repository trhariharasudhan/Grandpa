// Grandpa's line icons: one stroke style, 24x24, drawn with the text colour.
// Used instead of emoji everywhere in the app and the orb. Built with DOM
// calls (createElementNS), so the pages' strict CSP needs nothing extra.
//
//   GrandpaIcons.make("plus")          -> an <svg> element
//   <span data-icon="plus"></span>      -> filled in by GrandpaIcons.fill()
"use strict";

(function () {
  const NS = "http://www.w3.org/2000/svg";
  // Each icon: a list of [tag, attributes]. Paths are this project's own.
  const ICONS = {
    plus: [["path", { d: "M12 5v14M5 12h14" }]],
    send: [["path", { d: "M12 19V5M6 11l6-6 6 6" }]],
    stop: [["rect", { x: 7, y: 7, width: 10, height: 10, rx: 1.5, fill: "currentColor", stroke: "none" }]],
    mic: [["rect", { x: 9, y: 3, width: 6, height: 11, rx: 3 }], ["path", { d: "M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7" }]],
    "mic-off": [["rect", { x: 9, y: 3, width: 6, height: 11, rx: 3 }], ["path", { d: "M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7M4 4l16 16" }]],
    file: [["path", { d: "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" }], ["path", { d: "M14 3v5h5M9 13h6M9 17h4" }]],
    paperclip: [["path", { d: "M20 11.5l-8.2 8.2a5 5 0 0 1-7.1-7.1l8.5-8.5a3.3 3.3 0 0 1 4.7 4.7l-8.5 8.5a1.7 1.7 0 0 1-2.4-2.4l7.8-7.8" }]],
    orb: [["circle", { cx: 12, cy: 12, r: 8 }], ["circle", { cx: 12, cy: 12, r: 3.5, opacity: 0.5 }]],
    settings: [["circle", { cx: 12, cy: 12, r: 3 }], ["path", { d: "M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1" }]],
    menu: [["path", { d: "M4 6h16M4 12h16M4 18h16" }]],
    sidebar: [["rect", { x: 3, y: 4, width: 18, height: 16, rx: 2 }], ["path", { d: "M9 4v16" }]],
    close: [["path", { d: "M6 6l12 12M18 6L6 18" }]],
    more: [["circle", { cx: 5, cy: 12, r: 1.2, fill: "currentColor" }], ["circle", { cx: 12, cy: 12, r: 1.2, fill: "currentColor" }], ["circle", { cx: 19, cy: 12, r: 1.2, fill: "currentColor" }]],
    search: [["circle", { cx: 11, cy: 11, r: 6.5 }], ["path", { d: "M16 16l4.5 4.5" }]],
    edit: [["path", { d: "M4 20h4L19 9l-4-4L4 16z" }], ["path", { d: "M13.5 6.5l4 4" }]],
    "new-chat": [["path", { d: "M12 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-6" }], ["path", { d: "M18.5 3.5l2 2L13 13l-3 1 1-3z" }]],
    chat: [["path", { d: "M5 5h14a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H10l-4 3v-3H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z" }]],
    folder: [["path", { d: "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" }]],
    "folder-plus": [["path", { d: "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" }], ["path", { d: "M12 10v6M9 13h6" }]],
    copy: [["rect", { x: 8, y: 8, width: 12, height: 12, rx: 2 }], ["path", { d: "M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2" }]],
    check: [["path", { d: "M5 12.5l4.5 4.5L19 7.5" }]],
    speaker: [["path", { d: "M4 9.5h3.5L12 5.5v13l-4.5-4H4z" }], ["path", { d: "M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" }]],
    "thumb-up": [["path", { d: "M7 10.5V20H4.5a1 1 0 0 1-1-1v-7.5a1 1 0 0 1 1-1zM7 10.5l3.6-6.3a1.8 1.8 0 0 1 3.3 1.3l-.8 3.5h5.2a2 2 0 0 1 2 2.4l-1.3 6.6a2 2 0 0 1-2 1.6H7" }]],
    "thumb-down": [["path", { d: "M7 13.5V4H4.5a1 1 0 0 0-1 1v7.5a1 1 0 0 0 1 1zM7 13.5l3.6 6.3a1.8 1.8 0 0 0 3.3-1.3l-.8-3.5h5.2a2 2 0 0 0 2-2.4l-1.3-6.6a2 2 0 0 0-2-1.6H7" }]],
    wave: [["path", { d: "M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4" }]],
    retry: [["path", { d: "M4 12a8 8 0 0 1 14-5.3L20 9M20 4v5h-5" }], ["path", { d: "M20 12a8 8 0 0 1-14 5.3L4 15M4 20v-5h5" }]],
    incognito: [["path", { d: "M3 11h18M6 11l1.5-5h9L18 11" }], ["circle", { cx: 7.5, cy: 16, r: 2.5 }], ["circle", { cx: 16.5, cy: 16, r: 2.5 }], ["path", { d: "M10 16h4" }]],
    pin: [["path", { d: "M9 3h6l-1 6 4 4H6l4-4zM12 13v8" }]],
    trash: [["path", { d: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" }]],
    download: [["path", { d: "M12 4v11M7 10l5 5 5-5M5 20h14" }]],
    chevron: [["path", { d: "M9 6l6 6-6 6" }]],
    "chevron-down": [["path", { d: "M6 9l6 6 6-6" }]],
    sun: [["circle", { cx: 12, cy: 12, r: 4 }], ["path", { d: "M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" }]],
    moon: [["path", { d: "M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" }]],
    memory: [["path", { d: "M12 4a4 4 0 0 0-4 4 4 4 0 0 0-3 6.5A3.5 3.5 0 0 0 9 20h0a3 3 0 0 0 3-3V4z" }], ["path", { d: "M12 4a4 4 0 0 1 4 4 4 4 0 0 1 3 6.5A3.5 3.5 0 0 1 15 20h0a3 3 0 0 1-3-3" }]],
    command: [["rect", { x: 4, y: 5, width: 16, height: 14, rx: 2 }], ["path", { d: "M8 10l2.5 2L8 14M12.5 14H16" }]],
    app: [["rect", { x: 3, y: 4, width: 18, height: 16, rx: 2 }], ["path", { d: "M3 9h18" }]],
    power: [["path", { d: "M12 3v8" }], ["path", { d: "M7 6.5a7 7 0 1 0 10 0" }]],
    spark: [["path", { d: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z" }]],
    plug: [["path", { d: "M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4" }]],
    key: [["circle", { cx: 8, cy: 15, r: 4 }], ["path", { d: "M11 12l9-9M17 6l3 3M15 8l2 2" }]],
    warning: [["path", { d: "M12 4l9 16H3z" }], ["path", { d: "M12 10v4M12 17v.5" }]],
    crop: [["path", { d: "M7 3v14h14M3 7h14v14" }]],
    user: [["circle", { cx: "12", cy: "8", r: "4" }], ["path", { d: "M4.5 20c1.2-3.6 4-5.5 7.5-5.5s6.3 1.9 7.5 5.5" }]],
    card: [["rect", { x: "3", y: "5.5", width: "18", height: "13", rx: "2.5" }], ["path", { d: "M3 10h18M7 15h4" }]],
    help: [["circle", { cx: "12", cy: "12", r: "9" }], ["path", { d: "M9.6 9.3a2.5 2.5 0 0 1 4.8.9c0 1.7-2.4 2.1-2.4 3.6M12 17v.4" }]],
    shield: [["path", { d: "M12 3l7.5 3v5.5c0 4.5-3.2 8-7.5 9.5-4.3-1.5-7.5-5-7.5-9.5V6z" }]],
    sliders: [["path", { d: "M4 7h10M18 7h2M4 17h4M12 17h8" }], ["circle", { cx: "16", cy: "7", r: "2" }], ["circle", { cx: "10", cy: "17", r: "2" }]],
  };

  // Grandpa's mark (assets/brand/grandpa-mark.svg): the gold sail, the same
  // mark as the website and the app icon.
  const LOGO_PATH = "M156.6,925.8C155.5,920.6 154.0,885.0 154.0,863.0C154.0,695.4 212.7,547.0 333.9,408.0C349.9,389.7 388.9,350.4 408.0,333.4C480.8,268.6 566.1,211.8 661.5,164.5C722.9,134.1 790.0,106.9 851.2,87.6C870.7,81.5 877.0,80.1 877.0,81.9C877.0,82.6 873.0,88.4 868.2,94.8C818.4,160.7 774.4,245.0 747.0,327.0C713.1,428.6 704.0,525.3 719.5,619.2C726.9,664.2 743.2,717.2 763.0,761.0C785.7,811.0 812.6,854.6 852.4,905.4C857.2,911.5 857.8,913.0 855.9,913.0C853.4,913.0 819.2,897.1 788.0,881.6C675.6,825.5 589.8,765.2 514.0,689.1C489.2,664.3 459.0,630.8 459.0,628.2C459.0,627.0 460.8,626.9 469.8,627.5C519.2,630.7 564.1,645.0 609.4,672.0C637.5,688.8 669.4,713.0 692.4,734.9C697.4,739.7 692.3,731.6 654.2,674.5C610.1,608.4 564.2,539.9 537.5,500.5C521.2,476.4 519.0,472.5 519.0,467.5C519.0,458.0 555.3,395.8 605.0,320.0C615.3,304.3 624.1,290.8 624.5,290.0C626.8,286.1 596.7,313.5 581.0,329.6C548.6,362.9 524.0,394.2 499.0,433.9C494.3,441.3 488.8,449.0 486.8,451.0C484.2,453.6 478.3,456.8 466.8,461.9C421.2,482.3 384.5,504.2 353.5,529.5C308.8,566.1 274.1,609.5 244.9,665.6C241.1,672.9 238.0,679.2 238.0,679.5C238.0,679.9 241.8,674.9 246.5,668.5C263.9,644.7 282.2,623.7 302.7,603.9C343.8,564.3 389.2,533.5 443.8,508.1C458.9,501.0 482.2,491.2 487.6,489.6C490.1,488.9 493.0,492.6 520.5,531.5C528.7,543.0 545.2,566.3 557.1,583.2C589.1,628.4 588.9,628.0 585.6,628.0C584.9,628.0 581.4,626.7 577.9,625.1C568.4,620.8 550.8,615.4 536.9,612.4C521.6,609.2 492.9,608.0 477.3,609.9C427.4,616.1 375.3,642.1 322.0,687.4C290.2,714.4 253.5,756.4 227.0,796.0C205.7,827.7 180.4,875.3 166.3,910.0C162.4,919.6 158.7,927.6 158.1,927.8C157.5,928.0 156.8,927.1 156.6,925.8Z";
  let logoCount = 0;
  function logo(size) {
    const id = "grandpa-logo-gold-" + (logoCount += 1);
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "70 61 886 886");
    svg.setAttribute("height", String(size || 20));
    svg.setAttribute("width", String(size || 20));
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", "logo-svg");
    const defs = document.createElementNS(NS, "defs");
    const grad = document.createElementNS(NS, "linearGradient");
    grad.setAttribute("id", id);
    grad.setAttribute("x1", "0"); grad.setAttribute("y1", "1"); grad.setAttribute("x2", "1"); grad.setAttribute("y2", "0");
    [["0", "#9C7A3C"], ["0.55", "#C9A55E"], ["1", "#E2C687"]].forEach(function (s) {
      const stop = document.createElementNS(NS, "stop");
      stop.setAttribute("offset", s[0]); stop.setAttribute("stop-color", s[1]);
      grad.appendChild(stop);
    });
    // A slow light sweep across the gold (skipped when the user asks for
    // less motion): the gradient slides along and reflects back.
    grad.setAttribute("spreadMethod", "reflect");
    if (!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches)) {
      [["x1", "0;1;0"], ["x2", "1;2;1"]].forEach(function (a) {
        const anim = document.createElementNS(NS, "animate");
        anim.setAttribute("attributeName", a[0]); anim.setAttribute("values", a[1]);
        anim.setAttribute("dur", "6s"); anim.setAttribute("repeatCount", "indefinite");
        grad.appendChild(anim);
      });
    }
    defs.appendChild(grad); svg.appendChild(defs);
    const sail = document.createElementNS(NS, "path");
    sail.setAttribute("d", LOGO_PATH); sail.setAttribute("fill", "url(#" + id + ")");
    // pathLength 1 lets the stylesheet draw the outline in, then fill it.
    sail.setAttribute("pathLength", "1"); sail.setAttribute("stroke", "url(#" + id + ")");
    sail.setAttribute("class", "logo-sail");
    svg.appendChild(sail);
    return svg;
  }

  function make(name, size) {
    const parts = ICONS[name];
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", String(size || 18));
    svg.setAttribute("height", String(size || 18));
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.8");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", "icon-svg");
    (parts || []).forEach(([tag, attrs]) => {
      const node = document.createElementNS(NS, tag);
      Object.keys(attrs).forEach((key) => node.setAttribute(key, String(attrs[key])));
      svg.appendChild(node);
    });
    return svg;
  }

  // Replace the contents of every <… data-icon="name"> with its icon.
  function fill(root) {
    (root || document).querySelectorAll("[data-icon]").forEach((el) => {
      const size = Number(el.getAttribute("data-icon-size")) || undefined;
      const name = el.getAttribute("data-icon");
      const svg = name === "logo" ? logo(size) : make(name, size);
      el.textContent = "";
      el.appendChild(svg);
    });
  }

  window.GrandpaIcons = { make, logo, fill, names: Object.keys(ICONS) };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => fill());
  else fill();
})();
