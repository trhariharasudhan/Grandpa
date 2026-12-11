"""Grandpa installs on a phone as an app (manifest, icons, service worker)."""

from __future__ import annotations

import json

from grandpa.frontend.app.window import WEB_DIR
from grandpa.frontend.ui.avatar_server import STATIC_TYPES


def test_manifest_names_grandpa_and_its_icons_exist() -> None:
    manifest = json.loads((WEB_DIR / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["name"] == "Grandpa" and manifest["display"] == "standalone"
    sizes = {icon["sizes"] for icon in manifest["icons"]}
    assert {"192x192", "512x512"} <= sizes
    assert any(icon.get("purpose") == "maskable" for icon in manifest["icons"])
    for icon in manifest["icons"]:
        assert (WEB_DIR / icon["src"]).is_file(), icon["src"]
        assert "/" not in icon["src"]  # the phone server serves one level only


def test_page_links_the_manifest_and_allows_the_worker() -> None:
    page = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    assert 'rel="manifest" href="manifest.webmanifest"' in page
    assert "manifest-src 'self'" in page and "worker-src 'self'" in page


def test_service_worker_never_caches_pairing_or_api() -> None:
    worker = (WEB_DIR / "sw.js").read_text(encoding="utf-8")
    assert "FILES.includes(name)" in worker  # only the app shell is cached
    for name in ("manifest.webmanifest", "sw.js", "icon-192.png"):
        assert STATIC_TYPES.get("." + name.rsplit(".", 1)[1]), name
