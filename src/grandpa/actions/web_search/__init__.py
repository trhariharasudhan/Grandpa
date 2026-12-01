"""Safe modular web search layer for Grandpa."""

from grandpa.actions.web_search.automation import (
    WebSearchAutomation,
    handle_web_search_command,
)
from grandpa.actions.web_search.client import WebSearchClient
from grandpa.actions.web_search.models import (
    WebSearchAction,
    WebSearchQuery,
    WebSearchResponse,
    WebSearchResult,
)
from grandpa.actions.web_search.parser import WebSearchParser
from grandpa.actions.web_search.providers import WebSearchProviderConfig
from grandpa.actions.web_search.safety import WebSearchSafetyPolicy

__all__ = [
    "WebSearchAction",
    "WebSearchAutomation",
    "WebSearchClient",
    "WebSearchParser",
    "WebSearchProviderConfig",
    "WebSearchQuery",
    "WebSearchResponse",
    "WebSearchResult",
    "WebSearchSafetyPolicy",
    "handle_web_search_command",
]
