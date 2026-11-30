from contextlib import asynccontextmanager
import json
from typing import Any
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.database import SessionLocal, get_db, init_db
from app.db.models import Customer, SystemOutage, Ticket
from app.db.seed import seed_database
from app.schemas.ticket import HumanReviewRequest, TicketCreate, TicketResponse
from app.services.ticket_service import (
    apply_human_review,
    compute_metrics,
    list_tickets,
    process_new_ticket,
    ticket_to_response,
)
from app.tools.ops_tools import get_queue_capacity_summary
from app.tools.vector_store import get_vector_store


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    get_vector_store().index_kb_articles()
    yield


app = FastAPI(
    title="Intelligent Support Ticket Classification & Routing API",
    version="1.0.0",
    description="Multi-agent AI triage, RAG auto-resolution, guardrails, and workload-aware routing system.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, Any]:
    settings = get_settings()
    vs = get_vector_store()
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "kb_articles_indexed": vs.kb_collection.count(),
        "feedback_corrections_indexed": vs.feedback_collection.count(),
    }


@app.post("/api/tickets", response_model=TicketResponse, status_code=201)
def create_ticket(payload: TicketCreate, db: Session = Depends(get_db)) -> TicketResponse:
    return process_new_ticket(db, payload)


@app.get("/api/tickets", response_model=list[TicketResponse])
def get_tickets(
    status: str | None = Query(default=None),
    queue: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    requires_hitl: bool | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[TicketResponse]:
    return list_tickets(db, status=status, queue=queue, priority=priority, requires_hitl=requires_hitl)


@app.get("/api/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket_detail(ticket_id: str, db: Session = Depends(get_db)) -> TicketResponse:
    row = db.get(Ticket, ticket_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
    return ticket_to_response(row)


@app.post("/api/tickets/{ticket_id}/review", response_model=TicketResponse)
def review_ticket(
    ticket_id: str,
    review: HumanReviewRequest,
    db: Session = Depends(get_db),
) -> TicketResponse:
    updated = apply_human_review(db, ticket_id, review)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
    return updated


@app.get("/api/queues/status")
def queue_status(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return get_queue_capacity_summary(db)


@app.get("/api/customers")
def list_customers(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.query(Customer).order_by(Customer.arr.desc()).all()
    return [
        {
            "id": c.id,
            "email": c.email,
            "name": c.name,
            "company": c.company,
            "tier": c.tier,
            "arr": c.arr,
            "region": c.region,
        }
        for c in rows
    ]


@app.get("/api/outages")
def list_outages(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.query(SystemOutage).all()
    return [
        {
            "id": o.id,
            "product_area": o.product_area,
            "title": o.title,
            "severity": o.severity,
            "status": o.status,
            "keywords": json.loads(o.keywords_json or "[]"),
        }
        for o in rows
    ]


@app.post("/api/outages/{outage_id}/toggle")
def toggle_outage(outage_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    outage = db.get(SystemOutage, outage_id)
    if not outage:
        raise HTTPException(status_code=404, detail=f"Outage {outage_id} not found")
    outage.status = "RESOLVED" if outage.status == "ACTIVE" else "ACTIVE"
    db.commit()
    db.refresh(outage)
    return {"id": outage.id, "status": outage.status, "title": outage.title}


@app.get("/api/metrics")
def get_metrics(db: Session = Depends(get_db)) -> dict[str, Any]:
    return compute_metrics(db)
