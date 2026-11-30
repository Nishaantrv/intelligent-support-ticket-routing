import json
from sqlalchemy.orm import Session

from app.db.models import Customer, SupportAgent, SystemOutage


SEED_CUSTOMERS = [
    {
        "id": "CUST-1001",
        "email": "elena.vance@apexfintech.com",
        "name": "Elena Vance",
        "company": "Apex FinTech Corp",
        "tier": "Enterprise",
        "arr": 240000,
        "region": "US-East",
        "account_manager": "Marcus Sterling",
    },
    {
        "id": "CUST-1002",
        "email": "raj.patel@meridianhealth.io",
        "name": "Raj Patel",
        "company": "Meridian Health",
        "tier": "Enterprise",
        "arr": 185000,
        "region": "EU-West",
        "account_manager": "Clara Lindqvist",
    },
    {
        "id": "CUST-1003",
        "email": "sofia.chen@northstarretail.com",
        "name": "Sofia Chen",
        "company": "Northstar Retail",
        "tier": "Enterprise",
        "arr": 150000,
        "region": "US-West",
        "account_manager": "Marcus Sterling",
    },
    {
        "id": "CUST-1004",
        "email": "david.kim@luminalabs.dev",
        "name": "David Kim",
        "company": "Lumina Labs",
        "tier": "Pro",
        "arr": 24000,
        "region": "US-West",
        "account_manager": "Hannah Brooks",
    },
    {
        "id": "CUST-1005",
        "email": "amara.okafor@swiftlogistics.co",
        "name": "Amara Okafor",
        "company": "Swift Logistics",
        "tier": "Pro",
        "arr": 36000,
        "region": "EU-Central",
        "account_manager": "Hannah Brooks",
    },
    {
        "id": "CUST-1006",
        "email": "liam.oconnor@brightstudio.design",
        "name": "Liam O'Connor",
        "company": "Bright Studio",
        "tier": "Pro",
        "arr": 18000,
        "region": "EU-West",
        "account_manager": "Hannah Brooks",
    },
    {
        "id": "CUST-1007",
        "email": "maya.sharma@indiebuilder.app",
        "name": "Maya Sharma",
        "company": "IndieBuilder",
        "tier": "Free",
        "arr": 0,
        "region": "AP-South",
        "account_manager": "Self-Serve",
    },
    {
        "id": "CUST-1008",
        "email": "carlos.mendez@soloconsulting.net",
        "name": "Carlos Mendez",
        "company": "Solo Consulting",
        "tier": "Free",
        "arr": 0,
        "region": "US-East",
        "account_manager": "Self-Serve",
    },
    {
        "id": "CUST-1009",
        "email": "security@cobaltbank.com",
        "name": "Jordan Blake",
        "company": "Cobalt Bank",
        "tier": "Enterprise",
        "arr": 310000,
        "region": "US-East",
        "account_manager": "Marcus Sterling",
    },
    {
        "id": "CUST-1010",
        "email": "nina.kowalski@verveanalytics.ai",
        "name": "Nina Kowalski",
        "company": "Verve Analytics",
        "tier": "Pro",
        "arr": 42000,
        "region": "EU-Central",
        "account_manager": "Clara Lindqvist",
    },
]

SEED_AGENTS = [
    # Billing Ops
    {
        "id": "AGT-201",
        "name": "Priya Nair",
        "email": "priya.nair@cloudpulse.support",
        "queue": "billing-ops",
        "skills": ["invoices", "refunds", "stripe", "enterprise-billing", "tax"],
        "active_tickets": 3,
        "max_capacity": 8,
        "is_online": True,
        "seniority": "Senior",
    },
    {
        "id": "AGT-202",
        "name": "Owen Carter",
        "email": "owen.carter@cloudpulse.support",
        "queue": "billing-ops",
        "skills": ["subscriptions", "invoices", "payment-failure"],
        "active_tickets": 6,
        "max_capacity": 8,
        "is_online": True,
        "seniority": "Mid",
    },
    # Technical Tier 2
    {
        "id": "AGT-301",
        "name": "Kenji Takahashi",
        "email": "kenji.takahashi@cloudpulse.support",
        "queue": "tech-tier2",
        "skills": ["api", "webhooks", "outage", "latency", "kubernetes", "payments-api"],
        "active_tickets": 2,
        "max_capacity": 7,
        "is_online": True,
        "seniority": "Lead",
    },
    {
        "id": "AGT-302",
        "name": "Sarah Jenkins",
        "email": "sarah.jenkins@cloudpulse.support",
        "queue": "tech-tier2",
        "skills": ["data-export", "sql", "integrations", "sdk", "bugs"],
        "active_tickets": 5,
        "max_capacity": 7,
        "is_online": True,
        "seniority": "Senior",
    },
    {
        "id": "AGT-303",
        "name": "Diego Morales",
        "email": "diego.morales@cloudpulse.support",
        "queue": "tech-tier2",
        "skills": ["api", "bugs", "performance"],
        "active_tickets": 7,
        "max_capacity": 7,
        "is_online": True,
        "seniority": "Mid",
    },
    # Account Support
    {
        "id": "AGT-401",
        "name": "Chloe Bennett",
        "email": "chloe.bennett@cloudpulse.support",
        "queue": "account-support",
        "skills": ["sso", "saml", "mfa", "rbac", "password-reset"],
        "active_tickets": 2,
        "max_capacity": 10,
        "is_online": True,
        "seniority": "Senior",
    },
    {
        "id": "AGT-402",
        "name": "Tariq Al-Mansoor",
        "email": "tariq.almansoor@cloudpulse.support",
        "queue": "account-support",
        "skills": ["login", "permissions", "onboarding", "account-deletion"],
        "active_tickets": 4,
        "max_capacity": 10,
        "is_online": True,
        "seniority": "Mid",
    },
    # Security & Compliance
    {
        "id": "AGT-501",
        "name": "Rachel Vance",
        "email": "rachel.vance@cloudpulse.support",
        "queue": "secops-legal",
        "skills": ["breach", "unauthorized-access", "vulnerability", "soc2", "gdpr", "legal"],
        "active_tickets": 1,
        "max_capacity": 5,
        "is_online": True,
        "seniority": "Lead",
    },
    {
        "id": "AGT-502",
        "name": "Victor Lind",
        "email": "victor.lind@cloudpulse.support",
        "queue": "secops-legal",
        "skills": ["phishing", "abuse", "gdpr", "compliance"],
        "active_tickets": 2,
        "max_capacity": 5,
        "is_online": True,
        "seniority": "Senior",
    },
    # Enterprise VIP Escalation
    {
        "id": "AGT-601",
        "name": "Alicia Montgomery",
        "email": "alicia.montgomery@cloudpulse.support",
        "queue": "enterprise-vip",
        "skills": ["enterprise", "escalation", "outage", "executive", "billing", "api", "sso"],
        "active_tickets": 1,
        "max_capacity": 5,
        "is_online": True,
        "seniority": "Lead",
    },
    {
        "id": "AGT-602",
        "name": "Benny Zhao",
        "email": "benny.zhao@cloudpulse.support",
        "queue": "enterprise-vip",
        "skills": ["enterprise", "technical", "architecture", "sla"],
        "active_tickets": 3,
        "max_capacity": 5,
        "is_online": True,
        "seniority": "Senior",
    },
    # Product Feedback
    {
        "id": "AGT-701",
        "name": "Hannah Lindstrom",
        "email": "hannah.lindstrom@cloudpulse.support",
        "queue": "product-feedback",
        "skills": ["feature-request", "roadmap", "ux", "enterprise-feedback"],
        "active_tickets": 2,
        "max_capacity": 12,
        "is_online": True,
        "seniority": "Mid",
    },
]

SEED_OUTAGES = [
    {
        "id": "INC-2026-409",
        "product_area": "Payments & Checkout API",
        "title": "Elevated 502/503 errors on EU-West Payment Webhook & Checkout API",
        "severity": "P0",
        "status": "ACTIVE",
        "keywords": ["502", "503", "checkout", "payment gateway", "webhook timeout", "payments api", "gateway error"],
    },
    {
        "id": "INC-2026-412",
        "product_area": "Analytics Export",
        "title": "Intermittent delay in scheduled BigQuery & Parquet export jobs",
        "severity": "P1",
        "status": "ACTIVE",
        "keywords": ["parquet export", "scheduled export", "bigquery sync", "export stuck", "export delay"],
    },
]


def seed_database(db: Session) -> dict[str, int]:
    """Idempotently populate mock enterprise CRM, support specialists, and active outages."""
    created = {"customers": 0, "agents": 0, "outages": 0}

    for row in SEED_CUSTOMERS:
        if not db.get(Customer, row["id"]):
            db.add(Customer(**row))
            created["customers"] += 1

    for row in SEED_AGENTS:
        if not db.get(SupportAgent, row["id"]):
            db.add(
                SupportAgent(
                    id=row["id"],
                    name=row["name"],
                    email=row["email"],
                    queue=row["queue"],
                    skills_json=json.dumps(row["skills"]),
                    active_tickets=row["active_tickets"],
                    max_capacity=row["max_capacity"],
                    is_online=row["is_online"],
                    seniority=row["seniority"],
                )
            )
            created["agents"] += 1

    for row in SEED_OUTAGES:
        if not db.get(SystemOutage, row["id"]):
            db.add(
                SystemOutage(
                    id=row["id"],
                    product_area=row["product_area"],
                    title=row["title"],
                    severity=row["severity"],
                    status=row["status"],
                    keywords_json=json.dumps(row["keywords"]),
                )
            )
            created["outages"] += 1

    db.commit()
    return created
