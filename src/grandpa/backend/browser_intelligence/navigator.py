"""Smart navigator integrating DOM reading, link resolution, source verification, and browser control."""

from __future__ import annotations

from typing import Any

from grandpa.backend.browser_control import execute_browser_action
from grandpa.backend.browser_intelligence.link_resolver import resolve_target_link
from grandpa.backend.browser_intelligence.page_reader import read_current_browser_page
from grandpa.backend.browser_intelligence.source_verifier import verify_source


class SmartNavigator:
    """Intelligent navigation controller reusing safe visible-browser actions."""

    def open_url(self, url: str) -> dict[str, Any]:
        """Navigate visible browser to specified URL."""
        res = execute_browser_action("navigate", target=url)
        verification = verify_source(url)
        return {
            "status": res.status,
            "action": "navigate",
            "url": url,
            "verification": verification.to_dict(),
            "message": res.message,
        }

    def search_and_open_official(self, query: str) -> dict[str, Any]:
        """Perform search and navigate to the top verified official source result."""
        # Execute search action via browser control
        res = execute_browser_action("search", target=query)

        # Read current browser page
        page = read_current_browser_page()
        resolved = resolve_target_link(page, f"official {query}")

        if resolved and resolved.get("type") == "url":
            target_url = resolved["target"]
            nav_res = self.open_url(target_url)
            return {
                "status": "handled",
                "query": query,
                "navigated_to": target_url,
                "is_official": resolved.get("is_official", False),
                "message": f"Searched for '{query}' and navigated to official result: {target_url}",
                "details": nav_res,
            }

        return {
            "status": "handled",
            "query": query,
            "message": f"Searched for '{query}'. Visible search results ready.",
            "search_result": res.message,
        }

    def smart_navigate(self, goal_target: str) -> dict[str, Any]:
        """Intelligently resolve and execute navigation goal (e.g. 'Go to Installation')."""
        page = read_current_browser_page()
        resolved = resolve_target_link(page, goal_target)

        if not resolved:
            return {
                "status": "unsupported",
                "goal": goal_target,
                "message": f"Could not resolve target '{goal_target}' on current page.",
            }

        rtype = resolved.get("type")
        target_val = resolved.get("target", "")

        if rtype == "url":
            return self.open_url(target_val)
        elif rtype == "button":
            res = execute_browser_action("click", target=target_val)
            return {
                "status": res.status,
                "action": "click",
                "target": target_val,
                "message": res.message,
            }
        elif rtype == "heading":
            # browser_control has no scroll action (it falls through to its
            # "not supported yet" branch), so report that instead of claiming
            # a scroll that never happened.
            return {
                "status": "unsupported",
                "action": "scroll",
                "target": target_val,
                "message": (
                    f"Heading '{target_val}' is on the page, but scrolling to it "
                    "is not implemented."
                ),
            }

        return {
            "status": "handled",
            "goal": goal_target,
            "resolved": resolved,
            "message": f"Resolved target '{goal_target}'.",
        }

    def scroll_until_heading(
        self, heading_name: str, max_attempts: int = 5
    ) -> dict[str, Any]:
        """Report whether a heading is on the current page.

        Scrolling is not implemented (browser_control has no scroll action),
        so this reads the page once and fails loudly rather than claiming
        scrolls. ``max_attempts`` is kept for API compatibility.
        """
        page = read_current_browser_page()
        for h in page.headings:
            if heading_name.lower() in h.text.lower():
                return {
                    "status": "handled",
                    "heading": h.text,
                    "attempts": 0,
                    "message": f"Heading '{h.text}' is on the current page.",
                }
        return {
            "status": "unsupported",
            "heading": heading_name,
            "attempts": 0,
            "message": (
                f"Heading '{heading_name}' is not on the current page, and "
                "scrolling to find it is not implemented."
            ),
        }
