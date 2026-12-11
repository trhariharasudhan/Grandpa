"""The installed build must carry the voice packages' data files.

Found live on Captain's laptop (2026-12-11): the installed orb vanished on its
first spoken reply because Piper's espeak-ng-data was not in the build.
"""

from pathlib import Path

SPEC = Path(__file__).resolve().parents[1] / "scripts" / "release" / "grandpa.spec"


def test_spec_collects_voice_data() -> None:
    text = SPEC.read_text(encoding="utf-8")
    for package in ("piper", "faster_whisper", "openwakeword"):
        assert f'"{package}"' in text, package
    assert "collect_data_files(_voice_pkg)" in text
