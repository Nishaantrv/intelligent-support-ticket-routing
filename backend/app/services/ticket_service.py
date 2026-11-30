from datetime import datetime, timezone
import json
import time
import uuid
from typing import Any
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.agents.graph import build_ticket_workflow
from app.db.models import HumanFeedback, SupportAgent, Ticket
from app.schemas.ticket import HumanReviewRequest, TicketCreate, TicketResponse
from app.tools.feedback_tools import record_feedback_memory
from app.tools.ops_tools import calculate_sla_deadline
from app.tools.vector_store import get_vector_store


def ticket_to_response(row: Ticket) -> TicketResponse:
    return TicketResponse(
        id=row.id,
        subject=row.subject,
        redacted_body=row.redacted_body,
        customer_email=row.customer_email,
        customer_name=row.customer_name,
        customer_tier=row.customer_tier,
        channel=row.channel,
        status=row.status,  # type: ignore[arg-type]
        category=row.category,
        sub_category=row.sub_category,
        priority=row.priority,
        sentiment=row.sentiment,
        churn_risk=row.churn_risk,
        confidence=row.confidence,
        outage_linked=row.outage_linked,
        category_scores=json.loads(row.category_scores_json or "{}"),
        emotion_scores=json.loads(row.emotion_scores_json or "{}"),
        plain_english_summary=row.plain_english_summary or "",
        models_used=json.loads(row.models_used_json or "[]"),
        can_auto_resolve=row.can_auto_resolve,
        draft_response=row.draft_response,
        internal_agent_brief=row.internal_agent_brief,
        kb_citations=json.loads(row.kb_citations_json or "[]"),
        assigned_queue=row.assigned_queue,
        assigned_agent_id=row.assigned_agent_id,
        assigned_agent_name=row.assigned_agent_name,
        secondary_queues=json.loads(row.secondary_queues_json or "[]"),
        sla_deadline=row.sla_deadline,
        routing_rationale=row.routing_rationale,
        requires_hitl=row.requires_hitl,
        hitl_reasons=json.loads(row.hitl_reasons_json or "[]"),
        pii_redacted_count=row.pii_redacted_count,
        prompt_injection_detected=row.prompt_injection_detected,
        processing_time_ms=row.processing_time_ms,
        llm_provider_used=row.llm_provider_used,
        trace=json.loads(row.trace_json or "[]"),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def process_new_ticket(db: Session, payload: TicketCreate) -> TicketResponse:
    """Execute the full LangGraph multi-agent triage & routing pipeline and persist the ticket."""
    t0 = time.perf_counter()
    ticket_id = f"TKT-{uuid.uuid4().hex[:8].upper()}"

    workflow = build_ticket_workflow(db)
    final_state = workflow.invoke(
        {
            "ticket_id": ticket_id,
            "subject": payload.subject,
            "raw_body": payload.body,
            "customer_email": payload.customer_email.strip().lower(),
            "channel": payload.channel,
            "product_area_hint": payload.product_area,
            "trace": [],
        }
    )

    total_ms = round((time.perf_counter() - t0) * 1000, 1)
    intake = final_state["intake"]
    triage = final_state["triage"]
    rag = final_state["rag"]
    guardrails = final_state["guardrails"]
    routing = final_state["routing"]
    final_status = final_state["final_status"]

    all_models = list(dict.fromkeys([*(triage.get("models_used") or []), *(rag.get("models_used") or [])]))

    assigned_agent_id = routing.get("assigned_agent_id")
    if final_status == "ROUTED" and assigned_agent_id:
        agent = db.get(SupportAgent, assigned_agent_id)
        if agent:
            agent.active_tickets += 1

    ticket_row = Ticket(
        id=ticket_id,
        subject=payload.subject,
        raw_body=payload.body,
        redacted_body=final_state["redacted_body"],
        customer_email=payload.customer_email.strip().lower(),
        customer_name=intake.get("customer_name") or "Unknown",
        customer_tier=intake.get("customer_tier") or "Free",
        channel=payload.channel,
        status=final_status,
        category=triage["category"],
        sub_category=triage["sub_category"],
        priority=triage["priority"],
        sentiment=triage["sentiment"],
        churn_risk=triage["churn_risk"],
        confidence=float(triage["confidence"]),
        outage_linked=bool(triage.get("outage_linked", False)),
        category_scores_json=json.dumps(triage.get("category_scores", {})),
        emotion_scores_json=json.dumps(triage.get("emotion_scores", {})),
        plain_english_summary=rag.get("plain_english_summary", ""),
        models_used_json=json.dumps(all_models),
        can_auto_resolve=bool(rag.get("can_auto_resolve", False)),
        draft_response=rag.get("draft_response", ""),
        internal_agent_brief=rag.get("internal_agent_brief", ""),
        kb_citations_json=json.dumps(rag.get("kb_citations", [])),
        assigned_queue=routing["assigned_queue"],
        assigned_agent_id=assigned_agent_id,
        assigned_agent_name=routing.get("assigned_agent_name"),
        secondary_queues_json=json.dumps(routing.get("secondary_queues", [])),
        sla_deadline=routing.get("sla_deadline_iso"),
        routing_rationale=routing.get("routing_rationale", ""),
        requires_hitl=bool(guardrails.get("requires_hitl", False)),
        hitl_reasons_json=json.dumps(guardrails.get("hitl_reasons", [])),
        pii_redacted_count=int(final_state.get("pii_redacted_count", 0)),
        prompt_injection_detected=bool(guardrails.get("prompt_injection_detected", False)),
        processing_time_ms=total_ms,
        llm_provider_used=final_state.get("llm_provider_used", "local_hf"),
        trace_json=json.dumps(final_state.get("trace", [])),
    )
    db.add(ticket_row)
    db.commit()
    db.refresh(ticket_row)

    get_vector_store().index_ticket(
        ticket_id=ticket_row.id,
        subject=ticket_row.subject,
        redacted_body=ticket_row.redacted_body,
        category=ticket_row.category,
        priority=ticket_row.priority,
        assigned_queue=ticket_row.assigned_queue,
    )

    return ticket_to_response(ticket_row)


def apply_human_review(db: Session, ticket_id: str, review: HumanReviewRequest) -> TicketResponse | None:
    row = db.get(Ticket, ticket_id)
    if not row:
        return None

    orig_category = row.category
    orig_priority = row.priority
    orig_queue = row.assigned_queue

    if review.action == "override":
        if review.override_category:
            row.category = review.override_category
        if review.override_priority:
            row.priority = review.override_priority
            sla = calculate_sla_deadline(row.priority, row.customer_tier)
            row.sla_deadline = sla["sla_deadline_iso"]
        if review.override_queue:
            row.assigned_queue = review.override_queue
        if review.override_agent_id:
            agent = db.get(SupportAgent, review.override_agent_id)
            if agent:
                row.assigned_agent_id = agent.id
                row.assigned_agent_name = agent.name

    if row.status == "PENDING_HITL" and row.assigned_agent_id:
        agent = db.get(SupportAgent, row.assigned_agent_id)
        if agent:
            agent.active_tickets += 1

    row.status = "ROUTED"
    row.requires_hitl = False

    trace: list[dict[str, Any]] = json.loads(row.trace_json or "[]")
    trace.append(
        {
            "step": "hitl_human_review",
            "agent": f"Human Reviewer ({review.reviewer_name})",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "duration_ms": 0.0,
            "tools_called": ["record_feedback_memory"] if review.action == "override" else [],
            "summary": (
                f"Action={review.action.upper()} -> {row.category} / {row.priority} / queue={row.assigned_queue}"
                + (f" | Notes: {review.notes}" if review.notes else "")
            ),
            "details": {
                "action": review.action,
                "original": {"category": orig_category, "priority": orig_priority, "queue": orig_queue},
                "final": {"category": row.category, "priority": row.priority, "queue": row.assigned_queue},
                "notes": review.notes,
            },
        }
    )
    row.trace_json = json.dumps(trace)

    fb = HumanFeedback(
        ticket_id=row.id,
        reviewer_name=review.reviewer_name,
        action=review.action,
        original_category=orig_category,
        final_category=row.category,
        original_priority=orig_priority,
        final_priority=row.priority,
        original_queue=orig_queue,
        final_queue=row.assigned_queue,
        notes=review.notes,
    )
    db.add(fb)
    db.commit()
    db.refresh(row)
    db.refresh(fb)

    if review.action == "override":
        record_feedback_memory(
            feedback_id=f"FB-{fb.id}",
            subject=row.subject,
            redacted_body=row.redacted_body,
            original_category=orig_category,
            final_category=row.category,
            final_priority=row.priority,
            final_queue=row.assigned_queue,
            notes=review.notes,
        )

    return ticket_to_response(row)


def list_tickets(
    db: Session,
    *,
    status: str | None = None,
    queue: str | None = None,
    priority: str | None = None,
    requires_hitl: bool | None = None,
) -> list[TicketResponse]:
    q = db.query(Ticket)
    if status:
        q = q.filter(Ticket.status == status)
    if queue:
        q = q.filter(Ticket.assigned_queue == queue)
    if priority:
        q = q.filter(Ticket.priority == priority)
    if requires_hitl is not None:
        q = q.filter(Ticket.requires_hitl == requires_hitl)
    rows = q.order_by(desc(Ticket.created_at)).limit(200).all()
    return [ticket_to_response(r) for r in rows]


def compute_metrics(db: Session) -> dict[str, Any]:
    rows = db.query(Ticket).all()
    total = len(rows)
    feedback_rows = db.query(HumanFeedback).all()
    overrides = sum(1 for f in feedback_rows if f.action == "override")

    if total == 0:
        return {
            "total_tickets": 0,
            "auto_resolved_count": 0,
            "auto_resolve_rate_pct": 0.0,
            "pending_hitl_count": 0,
            "routed_count": 0,
            "p0_count": 0,
            "outage_linked_count": 0,
            "pii_masked_tickets": 0,
            "prompt_injections_blocked": 0,
            "avg_processing_ms": 0.0,
            "avg_confidence": 0.0,
            "human_reviews_total": len(feedback_rows),
            "human_overrides_total": overrides,
            "by_category": {},
            "by_priority": {},
            "by_queue": {},
        }

    auto_count = sum(1 for r in rows if r.status == "AUTO_RESOLVED")
    hitl_count = sum(1 for r in rows if r.status == "PENDING_HITL")
    routed_count = sum(1 for r in rows if r.status == "ROUTED")

    by_category: dict[str, int] = {}
    by_priority: dict[str, int] = {}
    by_queue: dict[str, int] = {}
    for r in rows:
        by_category[r.category] = by_category.get(r.category, 0) + 1
        by_priority[r.priority] = by_priority.get(r.priority, 0) + 1
        by_queue[r.assigned_queue] = by_queue.get(r.assigned_queue, 0) + 1

    return {
        "total_tickets": total,
        "auto_resolved_count": auto_count,
        "auto_resolve_rate_pct": round((auto_count / total) * 100.0, 1),
        "pending_hitl_count": hitl_count,
        "routed_count": routed_count,
        "p0_count": sum(1 for r in rows if r.priority == "P0"),
        "outage_linked_count": sum(1 for r in rows if r.outage_linked),
        "pii_masked_tickets": sum(1 for r in rows if r.pii_redacted_count > 0),
        "prompt_injections_blocked": sum(1 for r in rows if r.prompt_injection_detected),
        "avg_processing_ms": round(sum(r.processing_time_ms for r in rows) / total, 1),
        "avg_confidence": round(sum(r.confidence for r in rows) / total, 3),
        "human_reviews_total": len(feedback_rows),
        "human_overrides_total": overrides,
        "by_category": by_category,
        "by_priority": by_priority,
        "by_queue": by_queue,
    }
