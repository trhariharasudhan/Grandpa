"""Voice-first runtime for Grandpa."""

from grandpa.frontend.voice.conversation import VoiceConversation, VoiceMessage
from grandpa.frontend.voice.errors import (
    MicrophoneUnavailableError,
    VoiceConfigurationError,
    VoiceDependencyError,
    VoiceError,
    VoiceOutputUnavailableError,
    VoiceRecognitionError,
)
from grandpa.frontend.voice.session import VoiceRuntime, get_voice_runtime
from grandpa.frontend.voice.speech_input import SpeechInputEngine, SpeechInputResult
from grandpa.frontend.voice.speech_output import SpeechOutputEngine, SpeechOutputResult
from grandpa.frontend.voice.wake_word import WakeWordConfig, WakeWordDetector

__all__ = [
    "SpeechInputEngine",
    "SpeechInputResult",
    "SpeechOutputEngine",
    "SpeechOutputResult",
    "VoiceConversation",
    "VoiceConfigurationError",
    "VoiceDependencyError",
    "VoiceError",
    "VoiceOutputUnavailableError",
    "VoiceMessage",
    "VoiceRecognitionError",
    "MicrophoneUnavailableError",
    "VoiceRuntime",
    "WakeWordConfig",
    "WakeWordDetector",
    "get_voice_runtime",
]
