from datetime import datetime, timezone
import time
from typing import Any
from sqlalchemy.orm import Session

from app.schemas.ticket import GuardrailReport, IntakeOutput, RoutingOutput, TriageOutput
from app.tools.ops_tools import calculate_sla_deadline, get_available_agents


CATEGORY_TO_QUEUE: dict[str, str] = {
    "Billing & Payments": "billing-ops",
    "Technical Support": "tech-tier2",
    "Account & Access": "account-support",
    "Security & Compliance": "secops-legal",
    "Feature Request & Feedback": "product-feedback",
}


def _derive_required_skills(subject: str, body: str, triage: TriageOutput) -> list[str]:
    text = f"{subject} {body} {triage.sub_category}".lower()
    skill_keywords = [
        "invoices", "refunds", "stripe", "tax", "subscriptions",
        "api", "webhooks", "outage", "latency", "data-export", "sql", "integrations", "bugs",
        "sso", "saml", "mfa", "rbac", "password-reset", "permissions",
        "breach", "unauthorized-access", "vulnerability", "gdpr", "legal", "phishing",
        "enterprise", "escalation", "feature-request", "ux",
    ]
    matched = [s for s in skill_keywords if s.replace("-", " ") in text or s in text]
    if triage.outage_linked and "outage" not in matched:
        matched.append("outage")
    return matched


def run_routing_agent(
    db: Session,
    *,
    subject: str,
    redacted_body: str,
    intake: IntakeOutput,
    triage: TriageOutput,
    guardrails: GuardrailReport,
) -> tuple[RoutingOutput, dict[str, Any]]:
    """
    Agent 4: Routing & Assignment Agent.
    Uses operational tools (skill matching, live specialist workloads, overflow rules, SLA math)
    to select the optimal queue and human engineer.
    """
    t0 = time.perf_counter()
    started_at = datetime.now(timezone.utc).isoformat()
    tools_called = ["get_available_agents", "calculate_sla_deadline"]

    base_queue = CATEGORY_TO_QUEUE.get(triage.category, "tech-tier2")
    primary_queue = base_queue
    secondary_queues: list[str] = []

    # VIP / Enterprise routing policy:
    # - Security & Compliance always goes to secops-legal primarily, with enterprise-vip looped in
    # - Enterprise P0/P1 or High Churn tickets go to enterprise-vip primarily, with domain queue as secondary
    if triage.category == "Security & Compliance":
        primary_queue = "secops-legal"
        if intake.customer_tier == "Enterprise":
            secondary_queues.append("enterprise-vip")
    elif intake.customer_tier == "Enterprise" and (triage.priority in ("P0", "P1") or triage.churn_risk == "High"):
        primary_queue = "enterprise-vip"
        if base_queue != "enterprise-vip":
            secondary_queues.append(base_queue)

    # Legal escalation outside Security category tags secops-legal as secondary
    if any("legal_or_chargeback_risk" in f for f in guardrails.policy_flags) and primary_queue != "secops-legal":
        if "secops-legal" not in secondary_queues:
            secondary_queues.append("secops-legal")

    required_skills = _derive_required_skills(subject, redacted_body, triage)
    candidates = get_available_agents(db, primary_queue, required_skills=required_skills)

    overflow_triggered = False
    chosen_agent = None

    available = [c for c in candidates if c["free_slots"] > 0]
    if available:
        # For P0/P1 prefer Lead/Senior if available with matching skills, else top ranked
        if triage.priority in ("P0", "P1"):
            seniors = [c for c in available if c["seniority"] in ("Lead", "Senior")]
            chosen_agent = seniors[0] if seniors else available[0]
        else:
            chosen_agent = available[0]
    else:
        # Queue saturated -> check overflow queue (enterprise-vip or lowest-utilization fallback)
        overflow_triggered = True
        overflow_candidates = get_available_agents(db, "enterprise-vip", required_skills=required_skills)
        overflow_avail = [c for c in overflow_candidates if c["free_slots"] > 0]
        if overflow_avail:
            chosen_agent = overflow_avail[0]
            if "enterprise-vip" not in secondary_queues and primary_queue != "enterprise-vip":
                secondary_queues.append("enterprise-vip")
        elif candidates:
            chosen_agent = candidates[0]

    sla = calculate_sla_deadline(triage.priority, intake.customer_tier)

    rationale_parts = [
        f"Selected queue '{primary_queue}' for {triage.category} ({triage.priority}, {intake.customer_tier} tier)."
    ]
    if chosen_agent:
        rationale_parts.append(
            f"Assigned to {chosen_agent['name']} ({chosen_agent['seniority']}, load "
            f"{chosen_agent['active_tickets']}/{chosen_agent['max_capacity']}, "
            f"skill matches={chosen_agent['skill_matches']})."
        )
    if secondary_queues:
        rationale_parts.append(f"Notified secondary queue(s): {', '.join(secondary_queues)}.")
    if overflow_triggered:
        rationale_parts.append("Primary queue at capacity; overflow assignment applied.")
    rationale_parts.append(f"SLA target: {sla['sla_hours']}h.")

    output = RoutingOutput(
        assigned_queue=primary_queue,
        assigned_agent_id=chosen_agent["id"] if chosen_agent else None,
        assigned_agent_name=chosen_agent["name"] if chosen_agent else None,
        secondary_queues=secondary_queues,
        sla_deadline_iso=sla["sla_deadline_iso"],
        sla_hours=sla["sla_hours"],
        overflow_triggered=overflow_triggered,
        routing_rationale=" ".join(rationale_parts),
    )

    duration_ms = round((time.perf_counter() - t0) * 1000, 1)
    trace_step = {
        "step": "routing_assignment",
        "agent": "Routing & Assignment Agent",
        "started_at": started_at,
        "duration_ms": duration_ms,
        "tools_called": tools_called,
        "summary": (
            f"Queue={primary_queue} -> Specialist={output.assigned_agent_name or 'Unassigned'} "
            f"(SLA={sla['sla_hours']}h"
            + (f", secondary={secondary_queues}" if secondary_queues else "")
            + ")"
        ),
        "details": {
            "assigned_queue": primary_queue,
            "assigned_agent_id": output.assigned_agent_id,
            "assigned_agent_name": output.assigned_agent_name,
            "secondary_queues": secondary_queues,
            "required_skills": required_skills,
            "candidates_evaluated": len(candidates),
            "overflow_triggered": overflow_triggered,
            "sla_hours": sla["sla_hours"],
            "sla_deadline_iso": sla["sla_deadline_iso"],
        },
    }
    return output, trace_step
