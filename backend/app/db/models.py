from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    company: Mapped[str] = mapped_column(String(120))
    tier: Mapped[str] = mapped_column(String(32), default="Free")
    arr: Mapped[int] = mapped_column(Integer, default=0)
    region: Mapped[str] = mapped_column(String(40), default="US-East")
    account_manager: Mapped[str] = mapped_column(String(100), default="Unassigned")


class SupportAgent(Base):
    __tablename__ = "support_agents"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True)
    queue: Mapped[str] = mapped_column(String(64), index=True)
    skills_json: Mapped[str] = mapped_column(Text, default="[]")
    active_tickets: Mapped[int] = mapped_column(Integer, default=0)
    max_capacity: Mapped[int] = mapped_column(Integer, default=8)
    is_online: Mapped[bool] = mapped_column(Boolean, default=True)
    seniority: Mapped[str] = mapped_column(String(32), default="Mid")


class SystemOutage(Base):
    __tablename__ = "system_outages"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    product_area: Mapped[str] = mapped_column(String(80), index=True)
    title: Mapped[str] = mapped_column(String(200))
    severity: Mapped[str] = mapped_column(String(16), default="P0")
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    subject: Mapped[str] = mapped_column(String(240))
    raw_body: Mapped[str] = mapped_column(Text)
    redacted_body: Mapped[str] = mapped_column(Text)
    customer_email: Mapped[str] = mapped_column(String(160), index=True)
    customer_name: Mapped[str] = mapped_column(String(120), default="Unknown")
    customer_tier: Mapped[str] = mapped_column(String(32), default="Free")
    channel: Mapped[str] = mapped_column(String(32), default="web_form")
    status: Mapped[str] = mapped_column(String(32), default="ROUTED", index=True)

    category: Mapped[str] = mapped_column(String(80), index=True)
    sub_category: Mapped[str] = mapped_column(String(100), default="General")
    priority: Mapped[str] = mapped_column(String(8), index=True)
    sentiment: Mapped[str] = mapped_column(String(40), default="Neutral")
    churn_risk: Mapped[str] = mapped_column(String(16), default="Low")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    outage_linked: Mapped[bool] = mapped_column(Boolean, default=False)
    category_scores_json: Mapped[str] = mapped_column(Text, default="{}")
    emotion_scores_json: Mapped[str] = mapped_column(Text, default="{}")
    plain_english_summary: Mapped[str] = mapped_column(Text, default="")
    models_used_json: Mapped[str] = mapped_column(Text, default="[]")

    can_auto_resolve: Mapped[bool] = mapped_column(Boolean, default=False)
    draft_response: Mapped[str] = mapped_column(Text, default="")
    internal_agent_brief: Mapped[str] = mapped_column(Text, default="")
    kb_citations_json: Mapped[str] = mapped_column(Text, default="[]")

    assigned_queue: Mapped[str] = mapped_column(String(64), index=True)
    assigned_agent_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    assigned_agent_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    secondary_queues_json: Mapped[str] = mapped_column(Text, default="[]")
    sla_deadline: Mapped[str | None] = mapped_column(String(64), nullable=True)
    routing_rationale: Mapped[str] = mapped_column(Text, default="")

    requires_hitl: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    hitl_reasons_json: Mapped[str] = mapped_column(Text, default="[]")
    pii_redacted_count: Mapped[int] = mapped_column(Integer, default=0)
    prompt_injection_detected: Mapped[bool] = mapped_column(Boolean, default=False)

    processing_time_ms: Mapped[float] = mapped_column(Float, default=0.0)
    llm_provider_used: Mapped[str] = mapped_column(String(64), default="local_hf")
    trace_json: Mapped[str] = mapped_column(Text, default="[]")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class HumanFeedback(Base):
    __tablename__ = "human_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[str] = mapped_column(String(40), index=True)
    reviewer_name: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(24))
    original_category: Mapped[str] = mapped_column(String(80))
    final_category: Mapped[str] = mapped_column(String(80))
    original_priority: Mapped[str] = mapped_column(String(8))
    final_priority: Mapped[str] = mapped_column(String(8))
    original_queue: Mapped[str] = mapped_column(String(64))
    final_queue: Mapped[str] = mapped_column(String(64))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
