"""Local-first knowledge engine for Grandpa."""

from grandpa.database.knowledge.engine import (
    KnowledgeEngine,
    import_knowledge_document,
    knowledge_context,
    knowledge_diagnostics,
    knowledge_embedding_status,
    list_knowledge_documents,
    project_knowledge_summary,
    recent_knowledge_documents,
    related_knowledge,
    search_knowledge,
    semantic_search_knowledge,
    summarize_knowledge_document,
)

__all__ = [
    "KnowledgeEngine",
    "import_knowledge_document",
    "knowledge_context",
    "knowledge_diagnostics",
    "knowledge_embedding_status",
    "list_knowledge_documents",
    "project_knowledge_summary",
    "related_knowledge",
    "recent_knowledge_documents",
    "search_knowledge",
    "semantic_search_knowledge",
    "summarize_knowledge_document",
]
