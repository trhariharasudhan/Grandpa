from __future__ import annotations

import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import grandpa.actions.screen_awareness as screen_awareness
from grandpa.platform.server.routes import router


def test_active_window_unsupported_off_windows(monkeypatch):
    monkeypatch.setattr(screen_awareness.sys, "platform", "linux")

    result = screen_awareness.get_active_window_info()

    assert not result.supported
    assert "not supported" in result.message


def test_screenshot_unsupported_off_windows(monkeypatch):
    monkeypatch.setattr(screen_awareness.sys, "platform", "linux")

    result = screen_awareness.capture_screenshot()

    assert not result.supported
    assert "not supported" in result.message


def test_ocr_gracefully_handles_missing_backend(tmp_path):
    missing = tmp_path / "missing.png"

    assert screen_awareness.extract_text_from_image(str(missing)) == ""


def test_popup_error_classification():
    result = screen_awareness.classify_popup_or_error(
        "Application Error\nSomething failed. Retry Cancel",
        window_title="Error",
    )

    assert result.detected
    assert result.category == "application_error"
    assert result.severity == "error"
    assert "failed" in result.evidence


def test_security_popup_classification():
    result = screen_awareness.classify_popup_or_error("Password required\nAllow Deny")

    assert result.detected
    assert result.category == "permission"
    assert result.severity == "warning"


def test_detect_ui_elements_from_ocr_text():
    elements = screen_awareness.detect_ui_elements(
        "Search\nUsername:\nContinue\nCancel\nWelcome to the app"
    )

    roles = {element.role for element in elements}
    assert "button" in roles
    assert "field" in roles
    assert any(element.text == "Continue" for element in elements)


def test_navigation_suggestions_include_popup_and_buttons():
    popup = screen_awareness.classify_popup_or_error("Error failed Retry Cancel")
    elements = screen_awareness.detect_ui_elements("Retry\nCancel")

    suggestions = screen_awareness.build_navigation_suggestions(
        elements, popup, "Chrome"
    )

    assert any("error" in suggestion.lower() for suggestion in suggestions)
    assert any("Retry" in suggestion for suggestion in suggestions)


def test_screen_diagnostics_is_read_only_off_windows(monkeypatch):
    monkeypatch.setattr(screen_awareness.sys, "platform", "linux")

    result = screen_awareness.screen_diagnostics()

    assert result["platform"] == "linux"
    assert not result["supported"]
    assert result["local_only"]


def test_describe_screen_builds_structured_context(monkeypatch, tmp_path):
    screenshot_path = tmp_path / "screen.png"
    screenshot_path.write_bytes(b"not really an image")
    monkeypatch.setattr(
        screen_awareness,
        "get_active_window_info",
        lambda: screen_awareness.ScreenContext(
            supported=True,
            window_title="Example Error - Chrome",
            app_name="Chrome",
        ),
    )
    monkeypatch.setattr(
        screen_awareness,
        "capture_screenshot",
        lambda: screen_awareness.ScreenContext(
            supported=True,
            screenshot_path=str(screenshot_path),
            message="Screenshot saved.",
        ),
    )
    monkeypatch.setattr(
        screen_awareness,
        "extract_ocr_result",
        lambda path: screen_awareness.OcrResult(
            text="Application Error\nRetry\nCancel\nSearch",
            confidence=0.82,
            backend="mock",
            lines=("Application Error", "Retry", "Cancel", "Search"),
        ),
    )
    monkeypatch.setattr(
        screen_awareness,
        "get_visible_windows",
        lambda: [{"title": "Example Error - Chrome"}],
    )
    monkeypatch.setattr(
        screen_awareness, "_record_visual_context", lambda context: None
    )

    context = screen_awareness.describe_screen()

    assert context.supported
    assert context.popup and context.popup.detected
    assert context.ocr_confidence == 0.82
    assert any(element.role == "button" for element in context.elements)
    assert "Visible UI" in context.message


def test_screen_diagnostics_route(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    monkeypatch.setattr(
        screen_awareness,
        "screen_diagnostics",
        lambda: {
            "platform": "win32",
            "supported": True,
            "active_window": {
                "supported": True,
                "title": "Demo",
                "app_name": "Chrome",
                "message": "",
            },
            "screenshot": {
                "supported": True,
                "backends": ["Pillow ImageGrab"],
                "last_path": "",
            },
            "ocr": {
                "available": False,
                "backend": "unavailable",
                "text": "",
                "confidence": 0,
                "lines": [],
                "message": "",
            },
            "visible_window_count": 1,
            "local_only": True,
        },
    )

    response = TestClient(app).get("/v1/screen/diagnostics")

    assert response.status_code == 200
    assert response.json()["supported"] is True


# --- the screen is redacted at the OCR boundary --------------------------------


def test_ocr_text_is_redacted_before_anyone_sees_it(monkeypatch, tmp_path) -> None:
    """A screenshot contains whatever is on the display.

    The vision engine has always redacted its own reading of the screen. This
    path did not, and it is the one chat's "read my screen" uses, so a password
    manager or a terminal with a key in it was described verbatim.
    """
    import grandpa.actions.screen_awareness as sa

    # A real file the test owns. The path used to be the bare string "shot.png",
    # and the code under test deletes the screenshot once it has been read -- so a
    # relative path resolved against the working directory and it tried to unlink
    # <repo>/shot.png.
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"not really a png")

    secrets = "Password: hunter2hunter2\napi_key: sk_live_ABCDEFGH12345678"
    monkeypatch.setattr(
        sa,
        "capture_screenshot",
        lambda: sa.ScreenContext(supported=True, screenshot_path=str(shot)),
    )
    monkeypatch.setattr(
        sa,
        "get_active_window_info",
        lambda: sa.ScreenContext(supported=True, window_title="Notepad"),
    )
    monkeypatch.setattr(
        sa,
        "extract_ocr_result",
        lambda _path: sa.OcrResult(text=sa.redact_screen_text(secrets).text),
    )

    message = sa.describe_screen().message

    assert "hunter2hunter2" not in message
    assert "sk_live_ABCDEFGH12345678" not in message
    assert "[REDACTED_PASSWORD]" in message


def test_a_credential_screen_is_not_described_at_all(monkeypatch, tmp_path) -> None:
    """Redaction removes the shapes it knows; this is where the others live.

    No opt-out any more: this test carried ``real_actions`` only because its
    screenshot path was relative, so discarding the screenshot reached
    <repo>/shot.png. With a real file under tmp_path there is nothing outside the
    sandbox to delete.
    """
    import grandpa.actions.screen_awareness as sa

    shot = tmp_path / "shot.png"
    shot.write_bytes(b"not really a png")

    monkeypatch.setattr(
        sa,
        "capture_screenshot",
        lambda: sa.ScreenContext(supported=True, screenshot_path=str(shot)),
    )
    monkeypatch.setattr(
        sa,
        "get_active_window_info",
        lambda: sa.ScreenContext(supported=True, window_title="Windows Security"),
    )
    monkeypatch.setattr(
        sa, "extract_ocr_result", lambda _path: sa.OcrResult(text="Enter password")
    )

    context = sa.describe_screen()

    assert context.message == sa.SENSITIVE_SCREEN_MESSAGE
    assert context.ocr_text == ""


# --- a credential screen is never written to disk -----------------------------
#
# capture_screenshot saved a full-screen image to ~/.grandpa/screenshots with no
# check at all, and describe_screen -- where Phase 1.6 added the refusal -- only
# checked after that image was already on disk, and left it there. So refusing
# to describe a password manager still kept a picture of it.


@pytest.fixture
def temp_home(tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", classmethod(lambda cls: tmp_path))
    return tmp_path / ".grandpa" / "screenshots"


@pytest.fixture
def recorded_grabs(monkeypatch):
    from PIL import Image

    grabs: list[int] = []
    monkeypatch.setattr(
        "PIL.ImageGrab.grab",
        lambda *a, **k: grabs.append(1) or Image.new("RGB", (2, 2)),
    )
    return grabs


def _window(monkeypatch, title: str) -> None:
    import grandpa.actions.screen_awareness as sa

    monkeypatch.setattr(
        sa,
        "get_active_window_info",
        lambda: sa.ScreenContext(supported=True, window_title=title, app_name=title),
    )


@pytest.mark.skipif(sys.platform != "win32", reason="capture is Windows-only")
def test_a_credential_window_is_not_grabbed(monkeypatch, temp_home, recorded_grabs):
    import grandpa.actions.screen_awareness as sa

    _window(monkeypatch, "Windows Security")

    result = sa.capture_screenshot()

    assert result.message == sa.SENSITIVE_SCREEN_MESSAGE
    assert recorded_grabs == []
    assert not temp_home.exists() or list(temp_home.glob("*.png")) == []


@pytest.mark.skipif(sys.platform != "win32", reason="capture is Windows-only")
def test_a_screen_sensitive_only_by_its_text_is_captured_then_removed(
    monkeypatch, temp_home, recorded_grabs
):
    import grandpa.actions.screen_awareness as sa

    _window(monkeypatch, "Some App")
    monkeypatch.setattr(
        sa, "extract_ocr_result", lambda _p: sa.OcrResult(text="Recovery codes")
    )

    result = sa.describe_screen()

    assert result.message == sa.SENSITIVE_SCREEN_MESSAGE
    assert list(temp_home.glob("*.png")) == []


@pytest.mark.real_actions(
    reason="reaches the real grandpa.actions.screen_awareness.capture_screen_answer"
)
def test_a_refusal_is_reported_as_blocked_not_handled(monkeypatch) -> None:
    import grandpa.actions.screen_awareness as sa

    monkeypatch.setattr(
        sa,
        "capture_screenshot",
        lambda: sa.ScreenContext(supported=True, message=sa.SENSITIVE_SCREEN_MESSAGE),
    )

    assert sa.capture_screen_answer().status == "blocked"
