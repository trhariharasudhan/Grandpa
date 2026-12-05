from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

import grandpa.frontend.voice.speech_output as speech_output
from grandpa.database.core.context import ConversationContextBuilder
from grandpa.database.core.conversation import (
    MAX_CONVERSATION_MESSAGES,
    ConversationSession,
)
from grandpa.frontend.voice import (
    SpeechInputEngine,
    SpeechOutputEngine,
    VoiceRecognitionError,
    VoiceRuntime,
    WakeWordConfig,
    WakeWordDetector,
)
from grandpa.frontend.voice.conversation_mode import ConversationModeSession
from grandpa.frontend.voice.loop import VoiceLoopSession
from grandpa.frontend.voice.wake_word import DEFAULT_WAKE_PHRASE, WakeWordSession

pytestmark = [pytest.mark.core]


def test_wake_word_detection_extracts_command():
    detector = WakeWordDetector(
        WakeWordConfig(enabled=True, phrases=("hey grandpa", "grandpa"))
    )

    match = detector.detect("Hey Grandpa desktop summary")

    assert match.matched is True
    assert match.phrase == "hey grandpa"
    assert match.command_text == "desktop summary"
    assert match.confidence > 0.8


def test_disabled_wake_word_does_not_gate_transcript():
    detector = WakeWordDetector(WakeWordConfig(enabled=False))

    match = detector.detect("Grandpa desktop summary")

    assert match.matched is False
    assert match.command_text == "Grandpa desktop summary"


def test_speech_input_accepts_existing_transcript():
    engine = SpeechInputEngine()

    result = engine.listen(text="open notepad")

    assert result.status == "completed"
    assert result.transcript == "open notepad"
    assert result.engine == "provided_transcript"
    assert result.confidence == 0.99


def test_voice_runtime_capture_browser_transcript():
    runtime = VoiceRuntime()

    result = runtime.capture(text="turn on voice mode")

    assert result["ok"] is True
    assert result["status"] == "completed"
    assert result["transcript"] == "turn on voice mode"
    assert result["confidence"] == 0.99


def test_speech_input_empty_audio_is_friendly():
    with pytest.raises(VoiceRecognitionError) as excinfo:
        SpeechInputEngine().listen(audio_bytes=b"", audio_format="wav")

    assert "Empty audio was received." in str(excinfo.value.detail)


def test_voice_runtime_reports_missing_microphone():
    runtime = VoiceRuntime()

    result = runtime.listen()

    assert result["status"] == "microphone_unavailable"
    assert "No usable microphone was detected." in result["message"]
    assert "Windows microphone permissions" in result["message"]


def test_voice_runtime_recognition_failure_is_clean():
    class FailingInput:
        def listen(self, **_kwargs):
            raise VoiceRecognitionError()

    runtime = VoiceRuntime(speech_input=FailingInput())  # type: ignore[arg-type]

    result = runtime.listen(text="ignored")

    assert result["status"] == "recognition_failed"
    assert "I could not understand the audio." in result["message"]
    assert "Traceback" not in result["message"]


def test_voice_runtime_does_not_mislabel_programming_errors():
    class BuggyInput:
        def listen(self, **_kwargs):
            raise RuntimeError("unexpected bug")

    runtime = VoiceRuntime(speech_input=BuggyInput())  # type: ignore[arg-type]

    with pytest.raises(RuntimeError, match="unexpected bug"):
        runtime.listen(text="ignored")


def test_speech_output_dry_run_and_stop():
    output = SpeechOutputEngine()

    spoken = output.speak("Grandpa is ready.", dry_run=True)
    stopped = output.stop()

    assert spoken.status == "dry_run"
    assert spoken.spoken_text == "Grandpa is ready."
    assert stopped["status"] == "stopped"
    assert output.diagnostics()["state"] == "idle"


def test_speech_output_invokes_pyttsx3_backend(monkeypatch):
    calls = []

    monkeypatch.setattr(
        speech_output.importlib.util,
        "find_spec",
        lambda name: object() if name == "pyttsx3" else None,
    )
    monkeypatch.setattr(
        speech_output,
        "_speak_with_pyttsx3",
        lambda text, *, voice, rate: calls.append((text, voice, rate)),
    )

    output = SpeechOutputEngine(rate=170)
    result = output.speak("Opening Notepad.")

    assert result.status == "completed"
    assert calls == [("Opening Notepad.", "", 170)]


def test_voice_speak_falls_back_to_print_only_when_tts_missing(monkeypatch):
    monkeypatch.setattr(speech_output.importlib.util, "find_spec", lambda _name: None)
    runtime = VoiceRuntime()

    result = runtime.speak("Hello Grandpa")

    assert result["status"] == "fallback"
    assert result["engine"] == "print_only"
    assert "printed response only" in result["message"]


def test_voice_runtime_speak_mocked_success():
    class ReadyOutput:
        def speak(self, text, **_kwargs):
            from grandpa.frontend.voice import SpeechOutputResult

            return SpeechOutputResult("completed", "mock_tts", "spoken", text)

        def stop(self):
            return {"status": "stopped"}

        def diagnostics(self):
            return {"status": "ready", "engine": "mock_tts"}

    runtime = VoiceRuntime(speech_output=ReadyOutput())  # type: ignore[arg-type]

    result = runtime.speak("Hello Grandpa")

    assert result["status"] == "completed"
    assert result["engine"] == "mock_tts"


def test_voice_runtime_blocks_high_risk_voice_action():
    runtime = VoiceRuntime()

    result = runtime.listen(text="Hey Grandpa shutdown the computer")

    assert result["status"] == "blocked"
    assert result["risk_level"] == "HIGH"
    assert result["approval_required"] is True
    assert "approval flow" in result["message"].lower()


def test_voice_runtime_command_text_path_does_not_bypass_action_permissions():
    runtime = VoiceRuntime()

    result = runtime.command(text="delete all files on my desktop")

    assert result["status"] == "blocked"
    assert result["approval_required"] is True
    assert result["risk_level"] == "HIGH"


def test_voice_runtime_wake_gate():
    runtime = VoiceRuntime()

    result = runtime.listen(text="desktop summary", require_wake_word=True)

    assert result["status"] == "wake_word_not_detected"
    assert result["ok"] is False


def test_conversation_session_creation_and_message_add():
    session = ConversationSession()

    user = session.add_user_message("hello")
    assistant = session.add_assistant_message("hi there")
    history = session.history()

    assert history["session_id"] == session.session_id
    assert history["message_count"] == 2
    assert user["role"] == "user"
    assert assistant["role"] == "assistant"
    assert history["messages"][0]["content"] == "hello"


def test_conversation_session_keeps_latest_20_messages():
    session = ConversationSession()

    for index in range(MAX_CONVERSATION_MESSAGES + 5):
        session.add_user_message(f"message {index}")

    history = session.history()

    assert history["message_count"] == MAX_CONVERSATION_MESSAGES
    assert history["messages"][0]["content"] == "message 5"
    assert (
        history["messages"][-1]["content"] == f"message {MAX_CONVERSATION_MESSAGES + 4}"
    )


def test_conversation_session_clear_and_summary():
    session = ConversationSession()
    session.add_user_message("what is my voice status")
    session.add_assistant_message("Voice push-to-talk is ready.")

    summary = session.summary()
    cleared = session.clear()

    assert "what is my voice status" in summary["summary"]
    assert cleared["cleared"] == 2
    assert session.history()["messages"] == []


def test_conversation_context_builder_uses_latest_n_messages():
    session = ConversationSession()
    for index in range(5):
        session.add_user_message(f"user {index}")

    context = ConversationContextBuilder(session, max_messages=3).build()

    assert context["message_count"] == 3
    assert [message["content"] for message in context["messages"]] == [
        "user 2",
        "user 3",
        "user 4",
    ]
    assert context["context_text"] == "user: user 2\nuser: user 3\nuser: user 4"


def test_conversation_context_builder_trims_by_max_chars():
    session = ConversationSession()
    session.add_user_message("alpha beta gamma")
    session.add_assistant_message("delta epsilon")

    context = ConversationContextBuilder(session, max_messages=6, max_chars=24).build()

    assert len(context["context_text"]) <= 24
    assert context["message_count"] >= 1


def test_conversation_context_builder_ignores_empty_messages_and_preserves_order():
    session = ConversationSession()
    session.add_user_message("first")
    session.add_user_message("   ")
    session.add_assistant_message("second")

    context = ConversationContextBuilder(session).build()

    assert [message["role"] for message in context["messages"]] == ["user", "assistant"]
    assert [message["content"] for message in context["messages"]] == [
        "first",
        "second",
    ]


def test_wake_word_session_defaults_disabled(tmp_path):
    session = WakeWordSession(tmp_path / "wake_word.json")

    status = session.status()

    assert status["enabled"] is False
    assert status["listening"] is False
    assert status["wake_phrase"] == DEFAULT_WAKE_PHRASE
    assert status["always_listening"] is False
    assert status["microphone_required"] is False


def test_wake_word_session_persists_enabled_and_phrase(tmp_path):
    settings_path = tmp_path / "wake_word.json"
    session = WakeWordSession(settings_path)
    session.wake_phrase = "grandpa computer"
    session.enable()

    reloaded = WakeWordSession(settings_path)

    assert reloaded.status()["enabled"] is True
    assert reloaded.status()["listening"] is True
    assert reloaded.status()["wake_phrase"] == "grandpa computer"


def test_wake_word_session_mock_detection_updates_time(tmp_path):
    session = WakeWordSession(tmp_path / "wake_word.json")
    session.enable()

    result = session.detect_mock("please listen, hey grandpa")

    assert result["detected"] is True
    assert result["last_detection_time"] is not None
    assert session.status()["last_detection_time"] == result["last_detection_time"]


def test_voice_loop_defaults_disabled_and_stopped(tmp_path):
    loop = VoiceLoopSession(WakeWordSession(tmp_path / "wake_word.json"))

    status = loop.status()

    assert status["enabled"] is False
    assert status["running"] is False
    assert status["mode"] == "idle"
    assert status["microphone_required"] is False
    assert status["background_thread"] is False


def test_voice_loop_cannot_start_if_wake_word_disabled(tmp_path):
    loop = VoiceLoopSession(WakeWordSession(tmp_path / "wake_word.json"))
    loop.enable()

    status = loop.start()

    assert status["running"] is False
    assert status["mode"] == "error"
    assert (
        status["last_error"]
        == "Wake word must be enabled before starting the voice loop."
    )


def test_voice_loop_starts_after_wake_word_enabled(tmp_path):
    wake = WakeWordSession(tmp_path / "wake_word.json")
    wake.enable()
    loop = VoiceLoopSession(wake)
    loop.enable()

    status = loop.start()

    assert status["running"] is True
    assert status["mode"] == "waiting_for_wake_word"


def test_voice_loop_stop_returns_idle(tmp_path):
    wake = WakeWordSession(tmp_path / "wake_word.json")
    wake.enable()
    loop = VoiceLoopSession(wake)
    loop.enable()
    loop.start()

    status = loop.stop()

    assert status["running"] is False
    assert status["mode"] == "idle"


def test_voice_loop_simulate_wake_detected(tmp_path):
    wake = WakeWordSession(tmp_path / "wake_word.json")
    wake.enable()
    loop = VoiceLoopSession(wake)
    loop.enable()
    loop.start()

    result = loop.simulate_wake("HEY GRANDPA")

    assert result["detected"] is True
    assert result["mode"] == "listening_for_command"
    assert result["last_wake_detected_at"] is not None


def test_voice_loop_simulate_wake_invalid_returns_to_waiting(tmp_path):
    wake = WakeWordSession(tmp_path / "wake_word.json")
    wake.enable()
    loop = VoiceLoopSession(wake)
    loop.enable()
    loop.start()

    result = loop.simulate_wake("hello assistant")

    assert result["detected"] is False
    assert result["mode"] == "waiting_for_wake_word"


def test_conversation_mode_defaults_disabled():
    session = ConversationModeSession()

    status = session.status()

    assert status["enabled"] is False
    assert status["active"] is False
    assert status["timeout_seconds"] == 60
    assert status["turn_count"] == 0
    assert status["microphone_required"] is False
    assert status["background_thread"] is False


def test_conversation_mode_enable_disable_start_stop():
    session = ConversationModeSession()

    enabled = session.enable()
    started = session.start()
    stopped = session.stop()
    disabled = session.disable()

    assert enabled["enabled"] is True
    assert enabled["active"] is False
    assert started["enabled"] is True
    assert started["active"] is True
    assert started["last_activity_at"]
    assert stopped["active"] is False
    assert disabled["enabled"] is False
    assert disabled["active"] is False


def test_conversation_mode_touch_updates_turn_count_and_transcript():
    session = ConversationModeSession()
    session.start()

    touched = session.touch("what is my voice status")

    assert touched["active"] is True
    assert touched["turn_count"] == 1
    assert touched["last_transcript"] == "what is my voice status"
    assert touched["last_activity_at"]


def test_conversation_mode_timeout_expiration():
    session = ConversationModeSession(timeout_seconds=1)
    session.start()
    assert session.active is True
    session.last_activity_at = datetime.now(UTC) - timedelta(seconds=2)

    status = session.status()

    assert status["active"] is False
