from __future__ import annotations

import pytest

from grandpa.interface.speech.local_voice.service_client import (
    LocalVoiceServiceClient,
)


@pytest.mark.parametrize("timeout", [0, -1, float("inf"), float("nan"), True])
def test_invalid_synthesis_timeout_is_rejected(timeout):
    with pytest.raises(ValueError, match="finite positive number"):
        LocalVoiceServiceClient(synthesis_timeout_seconds=timeout)
