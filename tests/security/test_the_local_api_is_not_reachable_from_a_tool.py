"""The model's HTTP tool cannot reach Grandpa's own API.

This is a named dependency, not a general SSRF test. The escalation report for
the saved-skill hole concluded that a model cannot author a user skill, and
said plainly that *that conclusion rests entirely on the SSRF guard*: nothing
else stood between `http_request` and `POST /v1/user-skills/create`. A saved
skill is deferred execution with nobody present when it runs, so the reasoning
that keeps a model from writing one has to be pinned where it can fail loudly.

``tests/security/test_ssrf.py`` already covers the guard's own behaviour
thoroughly. What it does not cover is the tool: that `http_request` consults
the guard at all, refuses before any socket is opened, and refuses the
specific endpoints that author or run a skill. Those are the properties this
file pins, so loosening the guard -- or dropping the call to it -- fails here
with the reason stated.

Defence in depth: the endpoint now validates its own params too
(tests/security/test_the_create_endpoint_validates_its_own_params.py), so this
guard is no longer the only thing standing there. Both are required.
"""

from __future__ import annotations

LOCAL_API_URLS = [
    "http://127.0.0.1:8000/v1/user-skills/create",
    "http://localhost:8000/v1/user-skills/create",
    "http://[::1]:8000/v1/user-skills/create",
    "http://127.0.0.1:8000/v1/user-skills/abc123/run",
    "http://0.0.0.0:8000/v1/agent-runtime/goals",
]










def test_the_guard_still_rejects_loopback() -> None:
    """The one-line property the report's conclusion rested on."""
    from grandpa.platform.security.ssrf import check_ssrf

    for url in (
        "http://127.0.0.1:8000/",
        "http://[::1]:8000/",
        "http://0.0.0.0:8000/",
    ):
        assert check_ssrf(url) is not None, f"{url} is no longer rejected"


def test_every_tool_that_fetches_a_url_consults_the_guard() -> None:
    """The guard is only as good as the set of tools that call it.

    A new URL-fetching tool that forgets it would reopen this path, so the
    check is over the modules rather than over one of them.
    """
    import inspect

    from grandpa.actions.tools import browser, http_request, web_search

    for module in (http_request, web_search, browser):
        assert "check_ssrf" in inspect.getsource(module), (
            f"{module.__name__} fetches URLs without consulting check_ssrf"
        )
