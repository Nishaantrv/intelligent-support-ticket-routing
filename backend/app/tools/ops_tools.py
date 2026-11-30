from datetime import datetime, timedelta, timezone
import json
from typing import Any
from sqlalchemy.orm import Session

from app.db.models import SupportAgent, SystemOutage


SLA_MATRIX_HOURS: dict[str, dict[str, int]] = {
    "Enterprise": {"P0": 1, "P1": 4, "P2": 12, "P3": 24},
    "Pro": {"P0": 2, "P1": 8, "P2": 24, "P3": 48},
    "Free": {"P0": 8, "P1": 24, "P2": 48, "P3": 72},
}


def check_active_outages(db: Session, text: str, product_area: str | None = None) -> list[dict[str, Any]]:
    """Check active platform incidents matching keywords or product area."""
    active = db.query(SystemOutage).filter(SystemOutage.status == "ACTIVE").all()
    lower_text = text.lower()
    lower_area = (product_area or "").lower()

    matches: list[dict[str, Any]] = []
    for outage in active:
        keywords: list[str] = json.loads(outage.keywords_json or "[]")
        matched_kw = [kw for kw in keywords if kw.lower() in lower_text]
        if matched_kw:
            matches.append(
                {
                    "id": outage.id,
                    "product_area": outage.product_area,
                    "title": outage.title,
                    "severity": outage.severity,
                    "matched_keywords": matched_kw,
                }
            )
    return matches


def get_available_agents(
    db: Session,
    queue: str,
    required_skills: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Return online agents in the requested queue ranked by skill overlap and free capacity."""
    agents = (
        db.query(SupportAgent)
        .filter(SupportAgent.queue == queue, SupportAgent.is_online.is_(True))
        .all()
    )
    req_set = {s.lower() for s in (required_skills or [])}

    ranked: list[dict[str, Any]] = []
    for agent in agents:
        skills: list[str] = json.loads(agent.skills_json or "[]")
        skill_set = {s.lower() for s in skills}
        overlap = len(req_set & skill_set) if req_set else 0
        free_slots = max(0, agent.max_capacity - agent.active_tickets)
        utilization = agent.active_tickets / max(1, agent.max_capacity)
        ranked.append(
            {
                "id": agent.id,
                "name": agent.name,
                "queue": agent.queue,
                "seniority": agent.seniority,
                "skills": skills,
                "skill_matches": overlap,
                "active_tickets": agent.active_tickets,
                "max_capacity": agent.max_capacity,
                "free_slots": free_slots,
                "utilization": round(utilization, 2),
            }
        )

    ranked.sort(key=lambda a: (a["free_slots"] == 0, -a["skill_matches"], a["utilization"]))
    return ranked


def calculate_sla_deadline(priority: str, customer_tier: str) -> dict[str, Any]:
    """Deterministically compute SLA response/resolution target hours and UTC ISO deadline."""
    tier_map = SLA_MATRIX_HOURS.get(customer_tier, SLA_MATRIX_HOURS["Free"])
    sla_hours = tier_map.get(priority, 24)
    deadline = datetime.now(timezone.utc) + timedelta(hours=sla_hours)
    return {
        "sla_hours": sla_hours,
        "sla_deadline_iso": deadline.isoformat(),
    }


def get_queue_capacity_summary(db: Session) -> list[dict[str, Any]]:
    """Aggregate live capacity and workload across every support queue."""
    agents = db.query(SupportAgent).all()
    by_queue: dict[str, dict[str, Any]] = {}
    for agent in agents:
        bucket = by_queue.setdefault(
            agent.queue,
            {
                "queue": agent.queue,
                "online_agents": 0,
                "total_agents": 0,
                "active_tickets": 0,
                "max_capacity": 0,
                "agents": [],
            },
        )
        bucket["total_agents"] += 1
        if agent.is_online:
            bucket["online_agents"] += 1
        bucket["active_tickets"] += agent.active_tickets
        bucket["max_capacity"] += agent.max_capacity
        bucket["agents"].append(
            {
                "id": agent.id,
                "name": agent.name,
                "seniority": agent.seniority,
                "active_tickets": agent.active_tickets,
                "max_capacity": agent.max_capacity,
                "is_online": agent.is_online,
                "skills": json.loads(agent.skills_json or "[]"),
            }
        )

    summary = list(by_queue.values())
    for item in summary:
        item["utilization_pct"] = round(
            (item["active_tickets"] / max(1, item["max_capacity"])) * 100.0, 1
        )
    summary.sort(key=lambda q: q["queue"])
    return summary
