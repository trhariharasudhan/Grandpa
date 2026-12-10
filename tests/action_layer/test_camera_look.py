"""The orb's camera eye (backend/vision/camera.py)."""

from __future__ import annotations

import sys
import types

import pytest

from grandpa.backend.action_layer import catalogue
from grandpa.backend.action_layer.catalogue import Confirmation
from grandpa.backend.action_layer.model import RiskLevel
from grandpa.backend.vision import camera


def test_camera_always_asks_first() -> None:
    spec = catalogue.get("camera_look")
    assert spec.risk is RiskLevel.MEDIUM
    assert spec.confirmation is Confirmation.LAYER


@pytest.mark.real_actions(reason="cv2 is replaced; no camera is opened")
def test_without_opencv_it_says_how_to_add_it(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "cv2", None)
    answer = camera.camera_look_answer()
    assert answer.status == "unsupported" and "opencv" in answer.message


@pytest.mark.real_actions(reason="frame grab and vision model are faked")
def test_describes_one_frame_with_the_question(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "cv2", types.SimpleNamespace())
    monkeypatch.setattr(camera, "_grab_frame", lambda index=0: b"jpeg")
    seen = {}

    def fake(data, name, mime, prompt, **_):
        seen.update(data=data, prompt=prompt)
        return {
            "available": True,
            "model": "odin-eyes",
            "analysis": "A red mug.",
            "error": None,
        }

    monkeypatch.setattr(
        "grandpa.backend.vision.local_model.analyze_image_with_local_model", fake
    )
    answer = camera.camera_look_answer("what am I holding?")
    assert answer.status == "ok" and answer.message == "A red mug."
    assert seen == {"data": b"jpeg", "prompt": "what am I holding?"}


@pytest.mark.real_actions(reason="frame grab is faked")
def test_no_picture_is_explained(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "cv2", types.SimpleNamespace())
    monkeypatch.setattr(camera, "_grab_frame", lambda index=0: None)
    assert "camera" in camera.camera_look_answer().message.lower()
