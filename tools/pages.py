"""Write the site's extra pages and give every page the same header and footer.

    python tools/pages.py

Plain HTML out, no build step for GitHub Pages. Edit the content here, run,
commit the HTML. Numbers on the models page come from the Odin Engine
(`/api/show`, `/api/tags`) and the release notes from CHANGELOG.md; update
them by hand at release time.
"""

from __future__ import annotations

import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
BASE = "https://trhariharasudhan.github.io/Grandpa/"
VERSION = "20261226c"
CSP = (
    "default-src 'self'; script-src 'self' "
    "'sha256-BpLTGfBvUnM2xKnNrZePly3BfdtTTuPhr2mmTZmcWBs='; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; "
    "connect-src 'self'; object-src 'none'; base-uri 'self'; "
    "form-action 'none'; upgrade-insecure-requests"
)
THEME_SCRIPT = """<script>
  // Pick the theme before the page paints: saved choice, else the system's.
  (function () {
    var t = null;
    try { t = localStorage.getItem("gp-theme"); } catch (e) {}
    if (t !== "light" && t !== "dark") t = matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
    document.documentElement.dataset.theme = t;
    if ("IntersectionObserver" in window) document.documentElement.classList.add("js");
  })();
</script>"""

WORD = "".join(
    f'<span aria-hidden="true" style="--i:{i}">{ch}</span>' for i, ch in enumerate("Grandpa")
)
BRAND = (
    '<a class="brand" href="./" aria-label="Grandpa home"><span class="mark" data-mark></span>'
    f'<span class="word" aria-label="Grandpa">{WORD}</span></a>'
)
ARROW = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17 17 7M9 7h8v8"/></svg>'

NAV = [
    ("./#does", "Product", "home"),
    ("models.html", "Models", "models"),
    ("docs.html", "Docs", "docs"),
    ("releases.html", "Releases", "releases"),
    ("security.html", "Security", "security"),
]


def header(active: str) -> str:
    links = "\n".join(
        f'      <a href="{href}"{" aria-current=\"page\"" if key == active else ""}>{label}</a>'
        for href, label, key in NAV
    )
    return f"""<header class="top">
  <div class="wrap top-in">
    {BRAND}
    <nav class="nav" aria-label="Site">
{links}
    </nav>
    <div class="acts">
      <button class="theme" type="button" id="theme" aria-label="Switch theme">
        <svg class="sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/></svg>
        <svg class="moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z"/></svg>
      </button>
      <a class="btn btn-ghost btn-sm hide-sm" href="https://trident-tech.vercel.app/">Trident services</a>
      <a class="btn btn-main btn-sm" href="./#download" data-magnet>Download</a>
    </div>
  </div>
</header>"""


FOOTER = f"""<footer>
  <div class="wrap foot foot-4">
    <div>
      {BRAND}
      <p>A private AI assistant for Windows. Local models, your data on your PC.</p>
    </div>
    <div>
      <h4>Product</h4>
      <ul>
        <li><a href="./#download">Download</a></li>
        <li><a href="models.html">Odin models</a></li>
        <li><a href="releases.html">Release notes</a></li>
        <li><a href="intro.html">Introducing Grandpa</a></li>
      </ul>
    </div>
    <div>
      <h4>Help</h4>
      <ul>
        <li><a href="docs.html">Docs</a></li>
        <li><a href="docs.html#troubleshooting">Troubleshooting</a></li>
        <li><a href="docs.html#faq">FAQ</a></li>
        <li><a href="https://github.com/trhariharasudhan/Grandpa/issues">Report a problem</a></li>
      </ul>
    </div>
    <div>
      <h4>Trust</h4>
      <ul>
        <li><a href="security.html">Security</a></li>
        <li><a href="privacy.html">Privacy</a></li>
        <li><a href="terms.html">Terms</a></li>
        <li><a href="https://trident-tech.vercel.app/">Trident services</a></li>
      </ul>
    </div>
  </div>
  <p class="foot-word" aria-hidden="true">Grandpa</p>
  <div class="wrap legal"><span>Grandpa is a Trident product, made by <a href="https://trhariharasudhanportfolio.vercel.app/" target="_blank" rel="noopener noreferrer">Hari Hara Sudhan</a>.</span></div>
</footer>"""


def head(title: str, description: str, path: str, extra: str = "") -> str:
    url = BASE + path
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{title}</title>
<meta name="description" content="{description}">
<link rel="icon" href="mark.svg" type="image/svg+xml">
<link rel="icon" href="favicon.png" type="image/png">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Grandpa">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}og.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0a0b10">
{THEME_SCRIPT}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="style.css?v={VERSION}">
{extra}</head>
<body>
"""


def page(path: str, title: str, description: str, active: str, body: str) -> str:
    return (
        head(title, description, "" if path == "index.html" else path)
        + header(active)
        + "\n\n<main>\n"
        + body
        + "\n</main>\n\n"
        + FOOTER
        + f'\n\n<script src="app.js?v={VERSION}" defer></script>\n</body>\n</html>\n'
    )


def pill(status: str) -> str:
    cls = {"Available": "ok", "Beta": "beta", "Planned": "plan"}[status]
    return f'<span class="pill pill-{cls}">{status}</span>'


# ---------------------------------------------------------------- models ----

MODELS = [
    {
        "name": "odin-mini",
        "label": "Lite",
        "for": "PCs with less than 12 GB of memory, and quick short answers",
        "params": "494 million",
        "disk": "0.37 GB",
        "ctx": "Set by the Odin Engine",
        "speed": "about 34 tokens a second",
        "limits": "The smallest model: fine for short questions and everyday chat, weak at long reasoning, careful writing and Tamil. Check important facts.",
    },
    {
        "name": "odin-fast",
        "label": "Recommended",
        "for": "Most laptops with 12 to 24 GB of memory",
        "params": "4.0 billion",
        "disk": "2.33 GB",
        "ctx": "8,192 tokens",
        "speed": "about 7 tokens a second",
        "limits": "Good everyday answers in English, Tamil and Thanglish at reading speed on a laptop. Can still be wrong on facts and long maths; check what matters.",
    },
    {
        "name": "odin-brain",
        "label": "Best answers",
        "for": "PCs with 24 GB or more, or a graphics card with 6 GB or more",
        "params": "8.2 billion",
        "disk": "4.87 GB",
        "ctx": "8,192 tokens",
        "speed": "about 4 tokens a second",
        "limits": "The strongest answers of the three, but slow on a laptop without a graphics card. Can still be wrong; check what matters.",
    },
]


def model_card(i: int, m: dict) -> str:
    return f"""        <article class="card glow mcard" id="{m["name"]}">
          <span class="svc-top"><span>0{i}</span><span>{m["label"]}</span></span>
          <h3>{m["name"]}</h3>
          <p class="mcard-for">{m["for"]}.</p>
          <dl class="spec">
            <div><dt>Parameters</dt><dd>{m["params"]}</dd></div>
            <div><dt>Quantisation</dt><dd>4-bit (Q4_K_M)</dd></div>
            <div><dt>Download</dt><dd>{m["disk"]}</dd></div>
            <div><dt>Context</dt><dd>{m["ctx"]}</dd></div>
            <div><dt>Speed on our test laptop</dt><dd>{m["speed"]}</dd></div>
            <div><dt>Languages</dt><dd>English, Tamil, Thanglish</dd></div>
            <div><dt>Base model licence</dt><dd>Apache 2.0</dd></div>
            <div><dt>Status</dt><dd>{pill("Available")}</dd></div>
          </dl>
          <p class="mcard-limit"><b>Limits.</b> {m["limits"]}</p>
          <div class="cmd small"><code>/model {m["name"].split("-")[1]}</code></div>
        </article>"""


MODELS_BODY = f"""  <section class="band page-head">
    <div class="wrap">
      <p class="eyebrow-plain">Odin models</p>
      <h1>The models Grandpa thinks with</h1>
      <p class="lead">Grandpa runs one of three Odin models on your own PC. The installer picks the one that fits your computer; you can switch any time in chat with <code>/model</code>.</p>
    </div>
  </section>

  <section class="band band-top0">
    <div class="wrap">
      <div class="mcards">
{chr(10).join(model_card(i + 1, m) for i, m in enumerate(MODELS))}
      </div>
      <p class="fine">Numbers read from the Odin Engine on 26 December 2026. Speed: AMD Ryzen 5 7520U laptop, 16 GB memory, no graphics card; a graphics card makes every model much faster.</p>
    </div>
  </section>

  <section class="band band-top0">
    <div class="wrap two-col">
      <div>
        <h2>Which one will I get?</h2>
        <p>The installer looks at your PC and picks:</p>
        <ul class="ticks">
          <li><b>odin-mini</b> under 12 GB of memory</li>
          <li><b>odin-fast</b> from 12 GB to under 24 GB</li>
          <li><b>odin-brain</b> from 24 GB, or with a graphics card that has 6 GB or more</li>
        </ul>
        <p>To get another one later, type <code>grandpa model setup --yes --only brain</code> (or <code>mini</code>, <code>fast</code>) in a terminal.</p>
      </div>
      <div>
        <h2>How Odin models are made</h2>
        <p>Each Odin model is an open-source AI model, set up for Grandpa with its own instructions, memory and safety rules. We did not train the base models; their makers and licences are listed in the <a href="https://github.com/trhariharasudhan/Grandpa/blob/main/NOTICE">NOTICE</a> that ships with Grandpa. A model trained by us is planned after the first release.</p>
        <p>Every model runs on your PC through the Odin Engine. Your chats are not sent to us.</p>
      </div>
    </div>
  </section>"""


# ------------------------------------------------------------------ docs ----

DOCS = [
    ("install", "Install", """
<p>You need 64-bit Windows 10 or 11, about 8 GB of free disk and an internet connection for the first setup.</p>
<h3>With the installer</h3>
<ol>
  <li>Download <b>Grandpa-Setup.exe</b> from the <a href="./#download">download section</a>.</li>
  <li>Open it. Windows may show <b>Windows protected your PC</b>, because Grandpa is not code-signed yet: choose <b>More info</b>, then <b>Run anyway</b>.</li>
  <li>Follow the steps. Grandpa installs for your user only; no admin password is needed.</li>
  <li>On the last page keep <b>Download Grandpa's AI model now</b> ticked.</li>
</ol>
<h3>With one command</h3>
<p>In PowerShell:</p>
<div class="cmd"><code>irm https://trhariharasudhan.github.io/Grandpa/install.ps1 | iex</code></div>
<p>It checks your PC, downloads the installer, checks its SHA-256 checksum, installs Grandpa and sets up the model and voices.</p>
<h3>What gets downloaded the first time</h3>
<ul>
  <li>Grandpa itself: about 180 MB</li>
  <li>The Odin Engine, which runs the models: about 1.8 GB (kept inside Grandpa's folder)</li>
  <li>One Odin model: 0.4 to 4.9 GB, picked for your PC (<a href="models.html">see models</a>)</li>
  <li>Grandpa's voices: about 0.2 GB</li>
</ul>
<p>Use Wi-Fi if you can.</p>"""),
    ("first-steps", "First steps", """
<p><b>Desktop app:</b> open <b>Grandpa</b> from the Start menu and type in the box at the bottom.</p>
<p><b>Terminal:</b> open a new terminal and type <code>grandpa</code>. Type <code>/</code> to see the commands, <code>/help</code> for help, <code>/exit</code> to leave.</p>
<p>Things to try:</p>
<ul>
  <li>"Explain this error in simple words" and paste the error</li>
  <li>"Remind me at 6 pm to call amma"</li>
  <li>"Remember that my favourite colour is teal", then later "What do you remember about me?"</li>
  <li>"Make a note called groceries with rice, dal and curd"</li>
  <li>"Search the web for today's weather in Chennai"</li>
</ul>
<p>The terminal and the app chat only. They never open, change or delete anything on your PC.</p>"""),
    ("commands", "Terminal commands", """
<table class="tbl">
  <thead><tr><th scope="col">Command</th><th scope="col">What it does</th></tr></thead>
  <tbody>
    <tr><td><code>/help</code></td><td>Commands and tips</td></tr>
    <tr><td><code>/model</code></td><td>See or change the Odin model (<code>/model fast</code>)</td></tr>
    <tr><td><code>/memory</code></td><td>What Grandpa remembers; <code>/memory forget ...</code> removes it</td></tr>
    <tr><td><code>/notes</code></td><td>Your notes: list, search, open</td></tr>
    <tr><td><code>/reminders</code></td><td>Your reminders: list, cancel</td></tr>
    <tr><td><code>/search</code></td><td>Search the web and get a short answer with sources</td></tr>
    <tr><td><code>/voice</code></td><td>Grandpa's voice: status and test</td></tr>
    <tr><td><code>/profile</code></td><td>Your name and how Grandpa talks to you</td></tr>
    <tr><td><code>/history</code></td><td>This chat so far</td></tr>
    <tr><td><code>/status</code></td><td>Model, engine and memory at a glance</td></tr>
    <tr><td><code>/settings</code></td><td>Settings</td></tr>
    <tr><td><code>/doctor</code></td><td>Checks that everything is set up</td></tr>
    <tr><td><code>/clear</code></td><td>Clears the screen</td></tr>
    <tr><td><code>/exit</code></td><td>Leaves the chat</td></tr>
  </tbody>
</table>"""),
    ("memory", "Memory, notes and reminders", """
<p>Grandpa remembers what you ask it to remember, on your PC, in your Grandpa folder. Ask "what do you remember about me?" to see it, and "forget my favourite colour" or <code>/memory forget</code> to remove something.</p>
<p>Notes and reminders are saved the same way. Reminders pop up while Grandpa is running.</p>"""),
    ("voice", "Voice", f"""
<p>Grandpa answers in its own voice, in English and Tamil, made on your PC. Check it with <code>/voice test</code>.</p>
<p>Talking to Grandpa with a microphone is {pill("Beta")}: in the desktop app use the mic button. Speech recognition downloads itself the first time you use it.</p>"""),
    ("update", "Updating", """
<p>Grandpa tells you when a new version is out. Download the new installer and run it over the old one; your chats, memory and settings stay.</p>"""),
    ("uninstall", "Uninstall", """
<p>Windows Settings &gt; Apps &gt; Installed apps &gt; <b>Grandpa</b> &gt; Uninstall. Grandpa asks whether to delete your chats and memory too; the safe default is to keep them. The Odin Engine is removed with Grandpa. Downloaded models stay in your user folder (<code>.ollama</code>) so a reinstall does not download them again; delete that folder to free the space.</p>"""),
    ("troubleshooting", "Troubleshooting", """
<h3>"The Odin Engine is not running"</h3>
<p>Restart the PC (Grandpa starts the engine at sign-in), or run <code>grandpa model setup --for-this-pc</code>.</p>
<h3>Replies are slow</h3>
<p>A laptop without a graphics card answers at about reading speed with odin-fast. For quicker replies try <code>/model mini</code>. The first reply after starting takes a few seconds longer while the model loads.</p>
<h3>Windows protected your PC</h3>
<p>Choose <b>More info</b>, then <b>Run anyway</b>. This shows because Grandpa is not code-signed yet.</p>
<h3>Smart App Control blocked Grandpa</h3>
<p>Smart App Control blocks apps that are not signed. Grandpa cannot run while it is on; it can be turned off in Windows Security &gt; App &amp; browser control &gt; Smart App Control.</p>
<h3>Check everything at once</h3>
<p>Run <code>grandpa doctor</code>. It says READY when all is well, or what to fix.</p>"""),
    ("faq", "FAQ", """
<h3>Is it free?</h3>
<p>Yes. Terminal and desktop app chat are free, with no account.</p>
<h3>Does it work offline?</h3>
<p>Chat, memory, notes, reminders and voice work offline once set up. Web search and downloads need the internet.</p>
<h3>Are my chats sent anywhere?</h3>
<p>No. The models run on your PC. Only a web search you ask for goes online.</p>
<h3>Can it control my PC?</h3>
<p>Not in this release. PC control by voice, Grandpa Spider, is in testing and off.</p>
<h3>Mac or Linux?</h3>
<p>Not yet. Windows only for now.</p>
<h3>Where do I report a problem?</h3>
<p>On <a href="https://github.com/trhariharasudhan/Grandpa/issues">GitHub issues</a>. Please include what you did, what happened and the output of <code>grandpa doctor</code>.</p>"""),
]


def docs_body() -> str:
    toc = "\n".join(f'          <li><a href="#{key}">{title}</a></li>' for key, title, _ in DOCS)
    sections = "\n".join(
        f'        <section id="{key}" class="doc-sec">\n          <h2>{title}</h2>{text}\n        </section>'
        for key, title, text in DOCS
    )
    return f"""  <section class="band page-head">
    <div class="wrap">
      <p class="eyebrow-plain">Docs</p>
      <h1>Using Grandpa</h1>
      <p class="lead">Install it, talk to it, and fix the few things that can go wrong.</p>
    </div>
  </section>

  <div class="wrap docs">
    <nav class="docs-toc" aria-label="On this page">
      <ul>
{toc}
      </ul>
    </nav>
    <div class="docs-body doc">
{sections}
    </div>
  </div>"""


# -------------------------------------------------------------- releases ----

RELEASES_BODY = f"""  <section class="band page-head">
    <div class="wrap">
      <p class="eyebrow-plain">Releases</p>
      <h1>Release notes</h1>
      <p class="lead">What is in each version of Grandpa.</p>
    </div>
  </section>

  <section class="band band-top0">
    <div class="wrap doc">
      <article class="card glow rel">
        <span class="svc-top"><span>Latest</span><span>Windows 10 and 11, 64-bit</span></span>
        <h2>Grandpa 1.0.1, the first public release</h2>
        <p class="doc-date">Planned for 1 January 2027. The download appears here and on the <a href="./#download">download section</a> when it is published.</p>
        <dl class="spec">
          <div><dt>Installer</dt><dd>Grandpa-Setup.exe, about 180 MB</dd></div>
          <div><dt>Checksum</dt><dd>SHA-256 published with the release</dd></div>
          <div><dt>Code signing</dt><dd>Not signed yet (Windows shows a warning)</dd></div>
          <div><dt>Licence</dt><dd><a href="terms.html">Grandpa terms</a>; open-source parts in NOTICE</dd></div>
        </dl>
        <h3>What you get</h3>
        <ul>
          <li>Chat in the terminal and the desktop app, in English, Tamil and Thanglish. {pill("Available")}</li>
          <li>Reminders, notes and memory you control. {pill("Available")}</li>
          <li>Web search with a short answer and its sources. {pill("Available")}</li>
          <li>Grandpa's own voice in English and Tamil, made on your PC. {pill("Available")}</li>
          <li>Talking by microphone. {pill("Beta")}</li>
          <li>One installer that brings the Odin Engine and the right Odin model for your PC.</li>
        </ul>
        <h3>Safety and privacy</h3>
        <ul>
          <li>The terminal and app only chat; they never open, change or delete anything on your PC.</li>
          <li>A safety note appears under any answer that tells you to switch off a security check.</li>
          <li>The installer runs the Odin Engine only if it carries its maker's valid signature.</li>
          <li>Crafted Word, PowerPoint and Excel files are refused before they are read.</li>
          <li>Uninstalling keeps your chats and memory unless you choose to delete them.</li>
        </ul>
        <h3>Known issues</h3>
        <ul>
          <li>Windows shows "Windows protected your PC" the first time: More info, then Run anyway.</li>
          <li>On a laptop without a graphics card, odin-brain answers slowly; odin-fast is the better pick.</li>
          <li>Grandpa Spider (PC control by voice) is in testing and off.</li>
        </ul>
      </article>
      <p class="fine">Older versions: none yet.</p>
    </div>
  </section>"""


# -------------------------------------------------------------- security ----

SECURITY_BODY = """  <section class="band page-head">
    <div class="wrap">
      <p class="eyebrow-plain">Security</p>
      <h1>How Grandpa keeps your PC and data safe</h1>
      <p class="lead">What runs where, what we check, and how to tell us about a problem.</p>
    </div>
  </section>

  <section class="band band-top0">
    <div class="wrap doc">
      <h2>What runs on your PC</h2>
      <p>The Odin models, your chats, memory, notes, reminders and voice all run and stay on your computer, in your user folder. Grandpa does not send your chats to us.</p>
      <h2>What goes online</h2>
      <ul>
        <li>A web search you ask for (the question goes to the search service).</li>
        <li>Downloads during setup: Grandpa, the Odin Engine, the model and the voices.</li>
        <li>A small version check on this website to tell you about updates.</li>
      </ul>
      <h2>What we check for you</h2>
      <ul>
        <li>The one-line installer checks the installer's SHA-256 checksum before running it.</li>
        <li>The installer runs the Odin Engine only if its file is validly signed by its maker.</li>
        <li>Word, PowerPoint and Excel files with hidden tricks inside (entity attacks, oversized parts) are refused before Grandpa reads them.</li>
        <li>An answer that tells you to switch off a security check (for example SSL checks or the firewall) gets a safety note with the safer way.</li>
      </ul>
      <h2>What chat can and cannot do</h2>
      <p>The terminal and the desktop app only chat. They cannot open, change or delete anything on your PC, even if an answer or a web page says so. Grandpa's local server answers only on your own computer and needs a key.</p>
      <h2>Your control</h2>
      <p>Ask "what do you remember about me?" to see what Grandpa keeps, and tell it to forget anything. Uninstalling asks before deleting your data.</p>
      <h2>Open-source parts</h2>
      <p>Grandpa uses open-source software and models; each one and its licence is listed in the <a href="https://github.com/trhariharasudhan/Grandpa/blob/main/NOTICE">NOTICE</a>.</p>
      <h2>Report a security problem</h2>
      <p>Please do not post security problems in public. Open a <a href="https://github.com/trhariharasudhan/Grandpa/security/advisories/new">private report on GitHub</a> with what you found and how to reproduce it. We will answer and fix it as fast as we can.</p>
      <p class="doc-date">Last updated 26 December 2026.</p>
    </div>
  </section>"""


NOT_FOUND_BODY = """  <section class="band page-head">
    <div class="wrap doc">
      <p class="eyebrow-plain">404</p>
      <h1>That page is not here</h1>
      <p class="lead">It may have moved. Try one of these:</p>
      <ul>
        <li><a href="./">Home</a></li>
        <li><a href="docs.html">Docs</a></li>
        <li><a href="./#download">Download</a></li>
      </ul>
    </div>
  </section>"""


PAGES = [
    ("models.html", "Odin models | Grandpa", "The three Odin models Grandpa runs on your Windows PC: size, speed, hardware fit and limits.", "models", MODELS_BODY),
    ("docs.html", "Docs | Grandpa", "Install Grandpa, use the terminal and desktop app, memory, voice, troubleshooting and FAQ.", "docs", docs_body()),
    ("releases.html", "Release notes | Grandpa", "What is in each Grandpa release for Windows, with known issues.", "releases", RELEASES_BODY),
    ("security.html", "Security | Grandpa", "What Grandpa runs on your PC, what goes online, what it checks, and how to report a problem.", "security", SECURITY_BODY),
    ("404.html", "Page not found | Grandpa", "This page is not on the Grandpa website.", "", NOT_FOUND_BODY),
]


def restyle_existing(name: str, active: str) -> None:
    """Swap an existing page's header and footer for the shared ones."""
    path = SITE / name
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"<header class=\"top\">.*?</header>", header(active), text, count=1, flags=re.S)
    text = re.sub(r"<footer>.*?</footer>", FOOTER, text, count=1, flags=re.S)
    text = re.sub(r"style\.css\?v=\w+", f"style.css?v={VERSION}", text)
    text = re.sub(r"app\.js\?v=\w+", f"app.js?v={VERSION}", text)
    if 'property="og:image"' not in text:
        text = text.replace(
            '<meta name="theme-color"',
            f'<meta property="og:image" content="{BASE}og.png">\n<meta name="twitter:card" content="summary_large_image">\n<meta name="theme-color"',
            1,
        )
    path.write_text(text, encoding="utf-8")


def sitemap() -> None:
    pages = ["", "intro.html", "models.html", "docs.html", "releases.html", "security.html", "privacy.html", "terms.html"]
    urls = "\n".join(f"  <url><loc>{BASE}{p}</loc></url>" for p in pages)
    (SITE / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n',
        encoding="utf-8",
    )
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")


def main() -> None:
    for name, title, desc, active, body in PAGES:
        (SITE / name).write_text(page(name, title, desc, active, body), encoding="utf-8")
    for name, active in (("index.html", "home"), ("intro.html", ""), ("privacy.html", ""), ("terms.html", "")):
        restyle_existing(name, active)
    sitemap()
    print("pages written")


if __name__ == "__main__":
    main()
