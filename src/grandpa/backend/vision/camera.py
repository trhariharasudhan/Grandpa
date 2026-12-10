"""Grandpa's eye through the webcam: one picture, described, then thrown away.

Used by the orb and the character (``camera_look`` in the action layer, which
always asks the user first). One frame is taken, handed to the local vision
model (odin-eyes, through Ollama) with the user's question, and discarded:
nothing is written to disk and nothing leaves the PC.

Needs OpenCV (``pip install opencv-python-headless``); without it the action
says so instead of failing.
"""

from __future__ import annotations

import logging
from typing import Any

from grandpa.backend.screen_awareness import ScreenAnswer

logger = logging.getLogger(__name__)

DEFAULT_QUESTION = (
    "Describe what the webcam sees in two or three short sentences: the people "
    "(without guessing who they are), objects, and anything the user is holding up."
)


def _grab_frame(index: int = 0) -> bytes | None:
    """One JPEG frame from webcam ``index``, or None."""
    import cv2  # type: ignore[import-not-found]

    backend = getattr(cv2, "CAP_DSHOW", 0)
    cam = cv2.VideoCapture(index, backend)
    try:
        if not cam.isOpened():
            return None
        frame = None
        for _ in range(6):  # the first frames are often dark while it adjusts
            ok, frame = cam.read()
            if not ok:
                frame = None
        if frame is None:
            return None
        ok, jpeg = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        return bytes(jpeg) if ok else None
    finally:
        cam.release()


def camera_look_answer(question: str = "") -> ScreenAnswer:
    """Take one webcam picture and answer ``question`` about it."""
    try:
        import cv2  # noqa: F401  # type: ignore[import-not-found]
    except ImportError:
        return ScreenAnswer(
            "unsupported",
            "Camera support isn't installed (pip install opencv-python-headless).",
        )
    try:
        image = _grab_frame()
    except Exception as exc:  # noqa: BLE001 - a busy or missing camera
        logger.debug("camera failed", exc_info=True)
        return ScreenAnswer("error", f"I couldn't use the camera: {exc}")
    if not image:
        return ScreenAnswer(
            "error",
            "I couldn't get a picture from the camera. Is it connected, and "
            "allowed in Windows Settings > Privacy > Camera?",
        )
    from grandpa.backend.vision.local_model import analyze_image_with_local_model

    result: dict[str, Any] = analyze_image_with_local_model(
        image, "camera.jpg", "image/jpeg", (question or "").strip() or DEFAULT_QUESTION
    )
    text = str(result.get("analysis") or "").strip()
    if not text:
        reason = str(result.get("error") or "").strip()
        return ScreenAnswer(
            "error",
            "I took the picture but couldn't describe it"
            + (
                f": {reason}"
                if reason
                else ". Is the vision model (odin-eyes) installed?"
            ),
        )
    return ScreenAnswer("ok", text)


__all__ = ["camera_look_answer"]
