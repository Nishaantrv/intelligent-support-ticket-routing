from typing import Any

from app.tools.vector_store import get_vector_store


def search_knowledge_base(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Retrieve relevant CloudPulse KB articles & troubleshooting runbooks."""
    return get_vector_store().search_kb(query=query, top_k=top_k)


def search_similar_tickets(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Retrieve historically routed tickets semantically similar to the current issue."""
    return get_vector_store().search_similar_tickets(query=query, top_k=top_k)


def search_feedback_corrections(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Retrieve past human-in-the-loop overrides relevant to this ticket for few-shot guidance."""
    return get_vector_store().search_feedback_corrections(query=query, top_k=top_k)
