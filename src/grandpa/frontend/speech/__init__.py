"""Speech backends: hearing (faster-whisper) and the voices Grandpa speaks with.

Importing this package registers every backend whose libraries are
installed; a missing optional library just leaves that backend out.
"""

import importlib

_BACKENDS = (
    "faster_whisper",
    "piper_tts",
    "tamil_tts",
    "elevenlabs_tts",
    "kokoro_tts",
    "grandpa_voice_tts",
)

for _name in _BACKENDS:
    try:
        importlib.import_module(f".{_name}", __name__)
    except ImportError:
        pass
