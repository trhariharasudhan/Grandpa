// Admin: every customer, their plan, and plan changes.
// The database decides who may see this (profiles row-level security); this
// page only hides itself from people who are not admins.
(function () {
  "use strict";
  var sb = window.GrandpaAuth, el = window.gpEl, $ = function (id) { return document.getElementById(id); };
  var all = [], myId = null;

  function gate(text, signIn) {
    $("gate").hidden = false; $("admin").hidden = true;
    $("gate-msg").textContent = text; $("gate-signin").hidden = !signIn;
  }
  function when(t) { return t ? new Date(t).toLocaleDateString() : "never"; }

  function draw() {
    var q = $("q").value.trim().toLowerCase();
    var rows = $("rows"); rows.textContent = "";
    all.filter(function (p) { return !q || (p.email + " " + p.full_name).toLowerCase().indexOf(q) >= 0; })
      .forEach(function (p) {
        var tr = el("tr");
        var who = el("td"); who.appendChild(el("b", null, p.full_name || p.email)); if (p.full_name) who.appendChild(el("span", "sub", p.email));
        var plan = el("td"); var sel = el("select"); sel.setAttribute("aria-label", "Plan for " + p.email);
        ["free", "pro", "max"].forEach(function (v) { var o = el("option", null, v[0].toUpperCase() + v.slice(1)); o.value = v; o.selected = p.plan === v; sel.appendChild(o); });
        sel.addEventListener("change", function () { update(p, { plan: sel.value }, sel); });
        plan.appendChild(sel);
        var admin = el("td"); var box = el("input"); box.type = "checkbox"; box.checked = p.is_admin; box.disabled = p.id === myId;
        box.setAttribute("aria-label", "Admin: " + p.email);
        box.addEventListener("change", function () {
          if (!confirm((box.checked ? "Make " : "Remove ") + p.email + (box.checked ? " an admin?" : " as admin?"))) { box.checked = !box.checked; return; }
          update(p, { is_admin: box.checked }, box);
        });
        admin.appendChild(box);
        [who, plan, el("td", null, when(p.created_at)), el("td", null, when(p.last_seen_at)), admin].forEach(function (c) { tr.appendChild(c); });
        rows.appendChild(tr);
      });
    var week = Date.now() - 7 * 864e5;
    $("n-all").textContent = all.length;
    ["free", "pro", "max"].forEach(function (k) { $("n-" + k).textContent = all.filter(function (p) { return p.plan === k; }).length; });
    $("n-week").textContent = all.filter(function (p) { return new Date(p.created_at).getTime() > week; }).length;
  }

  function update(p, change, control) {
    control.disabled = true;
    sb.from("profiles").update(change).eq("id", p.id).select().single().then(function (r) {
      control.disabled = false;
      if (r.error) { $("admin-msg").textContent = "Not saved: " + r.error.message; load(); return; }
      Object.assign(p, r.data); $("admin-msg").textContent = "Saved " + p.email + "."; draw();
    });
  }

  function load() {
    sb.auth.getSession().then(function (s) {
      if (!s.data.session) return gate("Sign in with an admin account to see this page.", true);
      myId = s.data.session.user.id;
      sb.from("profiles").select("*").order("created_at", { ascending: false }).then(function (r) {
        if (r.error) return gate("Couldn't load customers: " + r.error.message);
        var me = (r.data || []).filter(function (p) { return p.id === myId; })[0];
        if (!me || !me.is_admin) return gate("This page is for Grandpa admins only.");
        all = r.data; $("gate").hidden = true; $("admin").hidden = false; draw();
      });
    });
  }
  $("q").addEventListener("input", draw);
  load();
})();
