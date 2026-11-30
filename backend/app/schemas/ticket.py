from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


CategoryType = Literal[
    "Billing & Payments",
    "Technical Support",
    "Account & Access",
    "Security & Compliance",
    "Feature Request & Feedback",
]

PriorityType = Literal["P0", "P1", "P2", "P3"]
SentimentType = Literal["Angry / Urgent", "Frustrated", "Neutral", "Positive"]
TicketStatusType = Literal["AUTO_RESOLVED", "PENDING_HITL", "ROUTED", "RESOLVED"]
ChannelType = Literal["email", "web_form", "chat", "api", "voice"]


class TicketCreate(BaseModel):
    subject: str = Field(..., min_length=3, max_length=240)
    body: str = Field(..., min_length=5, max_length=8000)
    customer_email: str = Field(..., description="Customer email address")
    channel: ChannelType = "web_form"
    product_area: Optional[str] = None


class IntakeOutput(BaseModel):
    clean_summary: str = Field(..., description="Concise 1-2 sentence normalized summary")
    language: str = Field(default="en")
    extracted_entities: dict[str, Any] = Field(default_factory=dict)
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    customer_tier: str = "Free"
    customer_arr: int = 0
    recent_ticket_count: int = 0
    recent_ticket_summary: str = ""
    product_area: str = "Core Platform"


class TriageOutput(BaseModel):
    category: CategoryType
    sub_category: str
    priority: PriorityType
    sentiment: SentimentType
    churn_risk: Literal["Low", "Medium", "High"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    outage_linked: bool = False
    active_outage_id: Optional[str] = None
    reasoning: str
    category_scores: dict[str, float] = Field(default_factory=dict)
    emotion_scores: dict[str, float] = Field(default_factory=dict)
    models_used: list[str] = Field(default_factory=list)


class KBCitation(BaseModel):
    doc_id: str
    title: str
    relevance_score: float
    snippet: str


class RAGOutput(BaseModel):
    kb_citations: list[KBCitation] = Field(default_factory=list)
    can_auto_resolve: bool = False
    resolution_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    draft_response: str = ""
    internal_agent_brief: str = ""
    plain_english_summary: str = ""
    models_used: list[str] = Field(default_factory=list)


class RoutingOutput(BaseModel):
    assigned_queue: str
    assigned_agent_id: Optional[str] = None
    assigned_agent_name: Optional[str] = None
    secondary_queues: list[str] = Field(default_factory=list)
    sla_deadline_iso: str
    sla_hours: int
    overflow_triggered: bool = False
    routing_rationale: str


class GuardrailReport(BaseModel):
    pii_redacted_count: int = 0
    pii_types_found: list[str] = Field(default_factory=list)
    prompt_injection_detected: bool = False
    policy_flags: list[str] = Field(default_factory=list)
    requires_hitl: bool = False
    hitl_reasons: list[str] = Field(default_factory=list)


class TicketResponse(BaseModel):
    id: str
    subject: str
    redacted_body: str
    customer_email: str
    customer_name: Optional[str] = None
    customer_tier: str
    channel: str
    status: TicketStatusType

    category: str
    sub_category: str
    priority: str
    sentiment: str
    churn_risk: str
    confidence: float
    outage_linked: bool = False
    category_scores: dict[str, float] = Field(default_factory=dict)
    emotion_scores: dict[str, float] = Field(default_factory=dict)
    plain_english_summary: str = ""
    models_used: list[str] = Field(default_factory=list)

    can_auto_resolve: bool = False
    draft_response: str = ""
    internal_agent_brief: str = ""
    kb_citations: list[dict[str, Any]] = Field(default_factory=list)

    assigned_queue: str
    assigned_agent_id: Optional[str] = None
    assigned_agent_name: Optional[str] = None
    secondary_queues: list[str] = Field(default_factory=list)
    sla_deadline: Optional[str] = None
    routing_rationale: str = ""

    requires_hitl: bool = False
    hitl_reasons: list[str] = Field(default_factory=list)
    pii_redacted_count: int = 0
    prompt_injection_detected: bool = False

    processing_time_ms: float = 0.0
    llm_provider_used: str = "local_hf"
    trace: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class HumanReviewRequest(BaseModel):
    reviewer_name: str = Field(default="Support Lead")
    action: Literal["approve", "override"] = "approve"
    override_category: Optional[CategoryType] = None
    override_priority: Optional[PriorityType] = None
    override_queue: Optional[str] = None
    override_agent_id: Optional[str] = None
    notes: str = ""


class ModelAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=4000)
