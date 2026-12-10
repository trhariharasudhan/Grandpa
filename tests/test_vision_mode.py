from __future__ import annotations

from io import BytesIO

import pytest
from PIL import Image

from grandpa.backend.vision.analyzer import PLACEHOLDER_ANALYSIS
from grandpa.backend.vision.session import VisionSession

pytestmark = pytest.mark.core


def _mock_local_model_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    import grandpa.backend.vision.session as vision_session

    monkeypatch.setattr(
        vision_session,
        "analyze_image_with_local_model",
        lambda *_args, **_kwargs: {
            "available": False,
            "model": None,
            "analysis": "",
            "error": "The Odin Engine isn't answering. Open Grandpa again, or press Retry in the app.",
        },
    )
    monkeypatch.setattr(
        vision_session,
        "local_model_status",
        lambda: {
            "available": False,
            "configured_model": None,
            "fallback_models": ["odin-eyes", "llava:latest"],
            "engine": "ollama",
        },
    )


def _image_bytes(image_format: str = "PNG") -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (2, 3), color=(10, 20, 30)).save(buffer, format=image_format)
    return buffer.getvalue()


def test_vision_session_default_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_local_model_unavailable(monkeypatch)
    session = VisionSession()

    status = session.status()

    assert status["enabled"] is False
    assert status["last_image_name"] is None
    assert status["live_capture"] is False
    assert status["screen_capture_enabled"] is False
    assert status["webcam_enabled"] is False


def test_no_real_vision_model_or_live_capture_is_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_local_model_unavailable(monkeypatch)
    session = VisionSession()

    result = session.analyze_image_bytes(
        _image_bytes("WEBP"), "sample.webp", "image/webp"
    )
    status = session.status()

    assert result["analysis"] == PLACEHOLDER_ANALYSIS
    assert result["success"] is True
    assert result["format"] == "webp"
    assert "model_analysis" in result
    assert status["live_capture"] is False
    assert status["screen_capture_enabled"] is False
    assert status["webcam_enabled"] is False


def test_local_model_ollama_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    import grandpa.backend.vision.local_model as local_model

    class UnavailableClient:
        def __init__(self, *_args, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def get(self, *_args, **_kwargs):
            raise httpx.ConnectError("offline")

    monkeypatch.setattr(local_model.httpx, "Client", UnavailableClient)

    result = local_model.analyze_image_with_local_model(
        _image_bytes(), "sample.png", "image/png", None
    )

    assert result == {
        "available": False,
        "model": None,
        "analysis": "",
        "error": "The Odin Engine isn't answering. Open Grandpa again, or press Retry in the app.",
    }


def test_local_model_missing_model_guidance(monkeypatch: pytest.MonkeyPatch) -> None:
    import grandpa.backend.vision.local_model as local_model

    class FakeResponse:
        status_code = 200
        text = ""

        def __init__(self, payload: dict):
            self._payload = payload

        def json(self):
            return self._payload

        def raise_for_status(self):
            return None

    class MissingModelClient:
        def __init__(self, *_args, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def get(self, *_args, **_kwargs):
            return FakeResponse({"models": [{"name": "qwen3:8b"}]})

    monkeypatch.setattr(local_model.httpx, "Client", MissingModelClient)
    monkeypatch.delenv("GRANDPA_VISION_MODEL", raising=False)
    monkeypatch.delenv("GRANDPA_EYES_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_VISION_MODEL", raising=False)

    result = local_model.analyze_image_with_local_model(
        _image_bytes(), "sample.png", "image/png", None
    )

    assert result == {
        "available": False,
        "model": "odin-eyes:latest",
        "analysis": "",
        "error": "Vision model is not installed. Run: ollama pull odin-eyes:latest",
    }
