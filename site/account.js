// Sign in, create an account, reset a password, see your plan.
(function () {
  "use strict";
  var sb = window.GrandpaAuth, $ = function (id) { return document.getElementById(id); };
  var mode = "in";
  var HERE = location.origin + location.pathname;

  function show(id) {
    ["signed-out", "signed-in", "reset"].forEach(function (s) { $(s).hidden = s !== id; });
  }
  function say(text, bad) { var m = $("msg"); m.textContent = text || ""; m.classList.toggle("bad", !!bad); }

  function setMode(next) {
    mode = next;
    $("tab-in").setAttribute("aria-selected", next === "in");
    $("tab-up").setAttribute("aria-selected", next === "up");
    $("name-row").hidden = next !== "up";
    $("submit").textContent = next === "up" ? "Create account" : "Sign in";
    $("password").autocomplete = next === "up" ? "new-password" : "current-password";
    $("forgot").hidden = next === "up";
    say("");
  }
  $("tab-in").addEventListener("click", function () { setMode("in"); });
  $("tab-up").addEventListener("click", function () { setMode("up"); });

  $("form").addEventListener("submit", function (e) {
    e.preventDefault();
    var email = $("email").value.trim(), password = $("password").value;
    if (!email || password.length < 8) return say("Enter your email and a password of at least 8 characters.", true);
    $("submit").disabled = true; say(mode === "up" ? "Creating your account..." : "Signing in...");
    var job = mode === "up"
      ? sb.auth.signUp({ email: email, password: password, options: { emailRedirectTo: HERE, data: { full_name: $("name").value.trim() } } })
      : sb.auth.signInWithPassword({ email: email, password: password });
    job.then(function (r) {
      $("submit").disabled = false;
      if (r.error) return say(r.error.message, true);
      if (mode === "up" && !r.data.session) return say("Check your email and click the link to finish creating your account.");
      load();
    });
  });

  $("forgot").addEventListener("click", function () {
    var email = $("email").value.trim();
    if (!email) return say("Type your email above first.", true);
    sb.auth.resetPasswordForEmail(email, { redirectTo: HERE }).then(function (r) {
      say(r.error ? r.error.message : "If that email has an account, a reset link is on its way.", !!r.error);
    });
  });

  $("reset-form").addEventListener("submit", function (e) {
    e.preventDefault();
    sb.auth.updateUser({ password: $("new-password").value }).then(function (r) {
      $("reset-msg").textContent = r.error ? r.error.message : "Password saved.";
      if (!r.error) setTimeout(load, 800);
    });
  });

  $("name-form").addEventListener("submit", function (e) {
    e.preventDefault();
    sb.rpc("update_my_profile", { new_name: $("me-name").value.trim() }).then(function (r) {
      if (!r.error) $("who").textContent = $("me-name").value.trim() || $("me-email").textContent;
    });
  });

  $("signout").addEventListener("click", function () { sb.auth.signOut().then(function () { show("signed-out"); setMode("in"); }); });

  function load() {
    sb.auth.getSession().then(function (r) {
      var session = r.data.session;
      if (!session) { show("signed-out"); return; }
      sb.from("profiles").select("email, full_name, plan, is_admin, created_at").eq("id", session.user.id).single().then(function (p) {
        var me = p.data || { email: session.user.email, full_name: "", plan: "free", is_admin: false, created_at: session.user.created_at };
        $("who").textContent = me.full_name || me.email;
        $("me-email").textContent = me.email;
        $("me-name").value = me.full_name || "";
        $("me-plan").textContent = { free: "Free", pro: "Pro", max: "Max" }[me.plan] || me.plan;
        $("me-plan").dataset.plan = me.plan;
        $("me-since").textContent = new Date(me.created_at).toLocaleDateString();
        $("admin-link").hidden = !me.is_admin;
        show("signed-in");
        sb.rpc("update_my_profile", { new_name: me.full_name || "" });
      });
    });
  }

  sb.auth.onAuthStateChange(function (event) {
    if (event === "PASSWORD_RECOVERY") show("reset");
  });
  setMode("in");
  load();
})();
