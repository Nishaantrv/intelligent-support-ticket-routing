from typing import Any
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.db.models import Customer, Ticket


def lookup_customer_crm(db: Session, email: str) -> dict[str, Any]:
    """Retrieve customer profile, subscription tier, ARR, and account owner from CRM."""
    normalized = email.strip().lower()
    customer = db.query(Customer).filter(Customer.email == normalized).first()
    if not customer:
        return {
            "found": False,
            "customer_id": None,
            "name": normalized.split("@")[0].replace(".", " ").title(),
            "company": normalized.split("@")[-1] if "@" in normalized else "Unknown",
            "tier": "Free",
            "arr": 0,
            "region": "US-East",
            "account_manager": "Self-Serve",
        }
    return {
        "found": True,
        "customer_id": customer.id,
        "name": customer.name,
        "company": customer.company,
        "tier": customer.tier,
        "arr": customer.arr,
        "region": customer.region,
        "account_manager": customer.account_manager,
    }


def get_recent_tickets(db: Session, email: str, limit: int = 5) -> list[dict[str, Any]]:
    """Fetch recent historical tickets submitted by this customer."""
    normalized = email.strip().lower()
    rows = (
        db.query(Ticket)
        .filter(Ticket.customer_email == normalized)
        .order_by(desc(Ticket.created_at))
        .limit(limit)
        .all()
    )
    return [
        {
            "id": row.id,
            "subject": row.subject,
            "category": row.category,
            "priority": row.priority,
            "status": row.status,
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in rows
    ]
