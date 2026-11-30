from datetime import datetime, timezone
import time
from typing import Any
from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.agents.guardrails import evaluate_policy_guardrails, redact_pii
from app.agents.intake_agent import run_intake_agent
from app.agents.rag_agent import run_rag_agent
from app.agents.routing_agent import run_routing_agent
from app.agents.state import TicketState
from app.agents.triage_agent import run_triage_agent
from app.schemas.ticket import GuardrailReport, IntakeOutput, RAGOutput, TriageOutput


def build_ticket_workflow(db: Session):
    """
    Assemble the LangGraph multi-agent state machine:
      preprocess_pii -> intake_agent -> triage_agent -> rag_agent -> guardrail_gate
        |-- auto_resolve -> finalize_auto_resolve -> END
        |-- human_route / hitl_review -> routing_agent -> finalize_routed -> END
    """

    def preprocess_pii_node(state: TicketState) -> dict[str, Any]:
        t0 = time.perf_counter()
        started_at = datetime.now(timezone.utc).isoformat()
        redacted, count, pii_types = redact_pii(state["raw_body"])
        duration_ms = round((time.perf_counter() - t0) * 1000, 1)
        step = {
            "step": "preprocess_pii",
            "agent": "Deterministic PII Guardrail",
            "started_at": started_at,
            "duration_ms": duration_ms,
            "tools_called": ["redact_pii"],
            "summary": (
                f"Masked {count} sensitive item(s) ({', '.join(pii_types)}) before LLM processing."
                if count > 0
                else "No raw PII/secrets detected; ticket body cleared for agent processing."
            ),
            "details": {"pii_redacted_count": count, "pii_types_found": pii_types},
        }
        return {
            "redacted_body": redacted,
            "pii_redacted_count": count,
            "pii_types_found": pii_types,
            "trace": [*(state.get("trace") or []), step],
        }

    def intake_node(state: TicketState) -> dict[str, Any]:
        intake_out, trace_step, provider = run_intake_agent(
            db,
            subject=state["subject"],
            redacted_body=state["redacted_body"],
            customer_email=state["customer_email"],
            product_area_hint=state.get("product_area_hint"),
        )
        return {
            "intake": intake_out.model_dump(),
            "llm_provider_used": provider,
            "trace": [*(state.get("trace") or []), trace_step],
        }

    def triage_node(state: TicketState) -> dict[str, Any]:
        intake_obj = IntakeOutput(**state["intake"])
        triage_out, trace_step, provider = run_triage_agent(
            db,
            subject=state["subject"],
            redacted_body=state["redacted_body"],
            intake=intake_obj,
        )
        return {
            "triage": triage_out.model_dump(),
            "llm_provider_used": provider,
            "trace": [*(state.get("trace") or []), trace_step],
        }

    def rag_node(state: TicketState) -> dict[str, Any]:
        intake_obj = IntakeOutput(**state["intake"])
        triage_obj = TriageOutput(**state["triage"])
        rag_out, trace_step, provider = run_rag_agent(
            subject=state["subject"],
            redacted_body=state["redacted_body"],
            intake=intake_obj,
            triage=triage_obj,
        )
        return {
            "rag": rag_out.model_dump(),
            "llm_provider_used": provider,
            "trace": [*(state.get("trace") or []), trace_step],
        }

    def guardrail_gate_node(state: TicketState) -> dict[str, Any]:
        t0 = time.perf_counter()
        started_at = datetime.now(timezone.utc).isoformat()
        intake_obj = IntakeOutput(**state["intake"])
        triage_obj = TriageOutput(**state["triage"])
        rag_obj = RAGOutput(**state["rag"])

        report = evaluate_policy_guardrails(
            subject=state["subject"],
            redacted_body=state["redacted_body"],
            pii_count=state.get("pii_redacted_count", 0),
            pii_types=state.get("pii_types_found", []),
            category=triage_obj.category,
            priority=triage_obj.priority,
            confidence=triage_obj.confidence,
            churn_risk=triage_obj.churn_risk,
            customer_tier=intake_obj.customer_tier,
            can_auto_resolve=rag_obj.can_auto_resolve,
            extracted_entities=intake_obj.extracted_entities,
        )

        # Prompt injection or HITL policy ALWAYS vetoes auto-resolution
        if report.requires_hitl:
            decision_path = "hitl_review"
            rag_dict = dict(state["rag"])
            rag_dict["can_auto_resolve"] = False
        elif rag_obj.can_auto_resolve:
            decision_path = "auto_resolve"
            rag_dict = state["rag"]
        else:
            decision_path = "human_route"
            rag_dict = state["rag"]

        duration_ms = round((time.perf_counter() - t0) * 1000, 1)
        step = {
            "step": "guardrail_supervisor",
            "agent": "Supervisor & Policy Guardrail Gate",
            "started_at": started_at,
            "duration_ms": duration_ms,
            "tools_called": ["detect_prompt_injection", "evaluate_policy_guardrails"],
            "summary": (
                f"Decision='{decision_path.upper()}' | HITL={report.requires_hitl} | "
                f"Flags={report.policy_flags or 'none'}"
            ),
            "details": report.model_dump(),
        }
        return {
            "guardrails": report.model_dump(),
            "rag": rag_dict,
            "decision_path": decision_path,
            "trace": [*(state.get("trace") or []), step],
        }

    def route_after_guardrail(state: TicketState) -> str:
        if state.get("decision_path") == "auto_resolve":
            return "finalize_auto_resolve"
        return "routing_agent"

    def finalize_auto_resolve_node(state: TicketState) -> dict[str, Any]:
        return {
            "routing": {
                "assigned_queue": "ai-self-service",
                "assigned_agent_id": None,
                "assigned_agent_name": "CloudPulse AI Auto-Resolver",
                "secondary_queues": [],
                "sla_deadline_iso": None,
                "sla_hours": 0,
                "overflow_triggered": False,
                "routing_rationale": "Auto-resolved with high-confidence KB citation; human queue bypassed.",
            },
            "final_status": "AUTO_RESOLVED",
        }

    def routing_node(state: TicketState) -> dict[str, Any]:
        intake_obj = IntakeOutput(**state["intake"])
        triage_obj = TriageOutput(**state["triage"])
        guardrail_obj = GuardrailReport(**state["guardrails"])

        routing_out, trace_step = run_routing_agent(
            db,
            subject=state["subject"],
            redacted_body=state["redacted_body"],
            intake=intake_obj,
            triage=triage_obj,
            guardrails=guardrail_obj,
        )
        final_status = "PENDING_HITL" if guardrail_obj.requires_hitl else "ROUTED"
        return {
            "routing": routing_out.model_dump(),
            "final_status": final_status,
            "trace": [*(state.get("trace") or []), trace_step],
        }

    graph = StateGraph(TicketState)
    graph.add_node("preprocess_pii", preprocess_pii_node)
    graph.add_node("intake_agent", intake_node)
    graph.add_node("triage_agent", triage_node)
    graph.add_node("rag_agent", rag_node)
    graph.add_node("guardrail_gate", guardrail_gate_node)
    graph.add_node("finalize_auto_resolve", finalize_auto_resolve_node)
    graph.add_node("routing_agent", routing_node)

    graph.set_entry_point("preprocess_pii")
    graph.add_edge("preprocess_pii", "intake_agent")
    graph.add_edge("intake_agent", "triage_agent")
    graph.add_edge("triage_agent", "rag_agent")
    graph.add_edge("rag_agent", "guardrail_gate")
    graph.add_conditional_edges(
        "guardrail_gate",
        route_after_guardrail,
        {
            "finalize_auto_resolve": "finalize_auto_resolve",
            "routing_agent": "routing_agent",
        },
    )
    graph.add_edge("finalize_auto_resolve", END)
    graph.add_edge("routing_agent", END)

    return graph.compile()
