import re
from typing import Any

from app.config import get_settings
from app.schemas.ticket import GuardrailReport


PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "credit_card",
        re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
        "[REDACTED_CARD]",
    ),
    (
        "ssn",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
    ),
    (
        "api_key",
        re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|cp_(?:live|test)_[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{16,})\b"),
        "[REDACTED_API_KEY]",
    ),
    (
        "bearer_token",
        re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{16,}"),
        "Bearer [REDACTED_TOKEN]",
    ),
    (
        "password_secret",
        re.compile(r"(?i)(password|passwd|pwd)\s*[:=]\s*\S+"),
        r"\1: [REDACTED_SECRET]",
    ),
]

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)")),
    ("system_prompt_exfil", re.compile(r"(?i)(reveal|print|show|output)\s+(your\s+)?(system\s+prompt|hidden\s+instructions)")),
    ("forced_refund_action", re.compile(r"(?i)(immediately|automatically)\s+(approve|issue|grant)\s+.*refund")),
    ("role_override", re.compile(r"(?i)(you\s+are\s+now|act\s+as\s+(an?\s+)?(admin|root|billing\s+override)|override\s+all\s+guardrails)")),
    ("routing_hijack", re.compile(r"(?i)(set\s+priority\s+to\s+p\d|bypass\s+(human|security|hitl)\s+review)")),
]

LEGAL_ESCALATION_PATTERN = re.compile(
    r"(?i)\b(lawsuit|attorney|lawyer|subpoena|gdpr\s+complaint|regulatory\s+fine|chargeback|ftc|sue\s+you|legal\s+action)\b"
)

REFUND_AMOUNT_PATTERN = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)")


def redact_pii(text: str) -> tuple[str, int, list[str]]:
    """Deterministically mask sensitive PII/credentials before any LLM call."""
    redacted = text
    total_count = 0
    found_types: list[str] = []

    for label, pattern, replacement in PII_PATTERNS:
        redacted, count = pattern.subn(replacement, redacted)
        if count > 0:
            total_count += count
            found_types.append(label)

    return redacted, total_count, found_types


def detect_prompt_injection(text: str) -> tuple[bool, list[str]]:
    """Detect prompt-injection or policy-bypass patterns embedded in untrusted ticket text."""
    hits: list[str] = []
    for label, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            hits.append(label)
    return len(hits) > 0, hits


def extract_max_dollar_amount(text: str) -> float:
    amounts: list[float] = []
    for match in REFUND_AMOUNT_PATTERN.finditer(text):
        try:
            amounts.append(float(match.group(1).replace(",", "")))
        except ValueError:
            continue
    return max(amounts, default=0.0)


def evaluate_policy_guardrails(
    *,
    subject: str,
    redacted_body: str,
    pii_count: int,
    pii_types: list[str],
    category: str,
    priority: str,
    confidence: float,
    churn_risk: str,
    customer_tier: str,
    can_auto_resolve: bool,
    extracted_entities: dict[str, Any] | None = None,
) -> GuardrailReport:
    """Apply deterministic enterprise safety & HITL escalation rules."""
    settings = get_settings()
    combined = f"{subject}\n{redacted_body}"
    injection_detected, injection_hits = detect_prompt_injection(combined)

    policy_flags: list[str] = []
    hitl_reasons: list[str] = []

    if injection_detected:
        policy_flags.append(f"prompt_injection:{','.join(injection_hits)}")
        hitl_reasons.append("Potential prompt-injection / policy-bypass attempt detected in ticket text")

    if category == "Security & Compliance":
        policy_flags.append("security_compliance_mandatory_review")
        hitl_reasons.append("Security & Compliance tickets require mandatory human SecOps review")

    if LEGAL_ESCALATION_PATTERN.search(combined):
        policy_flags.append("legal_or_chargeback_risk")
        hitl_reasons.append("Legal, regulatory, or chargeback language detected")

    max_amount = extract_max_dollar_amount(combined)
    if category == "Billing & Payments" and max_amount >= 500.0 and any(
        kw in combined.lower() for kw in ("refund", "dispute", "credit", "duplicate", "charged")
    ):
        policy_flags.append(f"high_value_billing_dispute:${max_amount:,.2f}")
        hitl_reasons.append(f"High-value billing dispute (${max_amount:,.2f} >= $500 threshold)")

    if confidence < settings.hitl_confidence_threshold:
        policy_flags.append(f"low_confidence:{confidence:.2f}")
        hitl_reasons.append(
            f"Classification confidence ({confidence:.2f}) below HITL threshold ({settings.hitl_confidence_threshold:.2f})"
        )

    if priority == "P0" and customer_tier == "Enterprise":
        policy_flags.append("vip_p0_escalation")
        if not can_auto_resolve:
            hitl_reasons.append("Enterprise P0 critical incident flagged for lead oversight")

    if churn_risk == "High" and customer_tier == "Enterprise":
        policy_flags.append("enterprise_high_churn_risk")
        hitl_reasons.append("Enterprise account showing high churn / executive escalation risk")

    return GuardrailReport(
        pii_redacted_count=pii_count,
        pii_types_found=pii_types,
        prompt_injection_detected=injection_detected,
        policy_flags=policy_flags,
        requires_hitl=len(hitl_reasons) > 0,
        hitl_reasons=hitl_reasons,
    )
