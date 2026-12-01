"""Voice-first runtime for Grandpa."""

from grandpa.interface.voice.conversation import VoiceConversation, VoiceMessage
from grandpa.interface.voice.errors import (
    MicrophoneUnavailableError,
    VoiceConfigurationError,
    VoiceDependencyError,
    VoiceError,
    VoiceOutputUnavailableError,
    VoiceRecognitionError,
)
from grandpa.interface.voice.session import VoiceRuntime, get_voice_runtime
from grandpa.interface.voice.speech_input import SpeechInputEngine, SpeechInputResult
from grandpa.interface.voice.speech_output import SpeechOutputEngine, SpeechOutputResult
from grandpa.interface.voice.wake_word import WakeWordConfig, WakeWordDetector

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
