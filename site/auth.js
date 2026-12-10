// Grandpa accounts (Supabase). Shared by account.html and admin.html.
//
// The publishable key below is meant to be public: what anyone can read or
// change is decided by row-level security in the database (profiles table:
// people read only their own row; only admins read all rows and change plans).
(function () {
  "use strict";
  var URL = "https://hprrwjmkusbxpyqjxxti.supabase.co";
  var KEY = "sb_publishable_y8jlv2xu5IP3tX9hLqo6-A_NdCeBEI0";
  window.GrandpaAuth = window.supabase.createClient(URL, KEY, {
    auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true }
  });
  window.gpEl = function (tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  };
})();
