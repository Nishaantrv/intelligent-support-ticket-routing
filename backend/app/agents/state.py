from typing import Any, TypedDict


class TicketState(TypedDict, total=False):
    # Raw input
    ticket_id: str
    subject: str
    raw_body: str
    customer_email: str
    channel: str
    product_area_hint: str | None

    # Pre-processing / PII
    redacted_body: str
    pii_redacted_count: int
    pii_types_found: list[str]

    # Agent outputs (serialized dicts)
    intake: dict[str, Any]
    triage: dict[str, Any]
    rag: dict[str, Any]
    guardrails: dict[str, Any]
    routing: dict[str, Any]

    # Decision & trace
    decision_path: str  # "auto_resolve" | "hitl_review" | "human_route"
    final_status: str   # "AUTO_RESOLVED" | "PENDING_HITL" | "ROUTED"
    llm_provider_used: str
    trace: list[dict[str, Any]]
