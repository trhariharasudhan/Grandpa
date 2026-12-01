"""Safe modular web search layer for Grandpa."""

from grandpa.backend.web_search.automation import (
    WebSearchAutomation,
    handle_web_search_command,
)
from grandpa.backend.web_search.client import WebSearchClient
from grandpa.backend.web_search.models import (
    WebSearchAction,
    WebSearchQuery,
    WebSearchResponse,
    WebSearchResult,
)
from grandpa.backend.web_search.parser import WebSearchParser
from grandpa.backend.web_search.providers import WebSearchProviderConfig
from grandpa.backend.web_search.safety import WebSearchSafetyPolicy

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
