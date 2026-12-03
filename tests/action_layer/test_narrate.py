"""Plain-words status lines for the 'Grandpa is working' card."""

from grandpa.backend.action_layer import narrate


def test_actions_are_described_with_what_they_are_for() -> None:
    assert narrate.describe("web_search", {"query": "tamil nadu news"}) == (
        "Searching the web for “tamil nadu news”"
    )
    assert narrate.describe("datetime_now", {}) == "Checking the date and time"
    assert narrate.describe("app_open", {"name": "notepad"}) == "Opening notepad"
    assert narrate.describe("volume_set", {}) == "Changing the volume"
    assert narrate.describe("something_new", {}) == "Running something new"


def test_long_values_are_shortened() -> None:
    line = narrate.describe("web_search", {"query": "x" * 200})
    assert len(line) < 80 and line.endswith("…”")


def test_report_goes_to_the_sink_of_this_thread_only() -> None:
    seen: list[str] = []
    narrate.report("nobody listening")  # no sink: nothing happens
    narrate.set_status_sink(seen.append)
    try:
        narrate.report("Reading your message")
    finally:
        narrate.set_status_sink(None)
    narrate.report("after")
    assert seen == ["Reading your message"]
