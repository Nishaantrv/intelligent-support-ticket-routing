from contextlib import asynccontextmanager
import json
from pathlib import Path
from typing import Any
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agents.hf_models import get_hf_hub
from app.config import ROOT_DIR, get_settings
from app.db.database import SessionLocal, engine, get_db, init_db
from app.db.models import Customer, SystemOutage, Ticket
from app.db.seed import seed_database
from app.schemas.ticket import HumanReviewRequest, ModelAnalyzeRequest, TicketCreate, TicketResponse
from app.services.ticket_service import (
    apply_human_review,
    compute_metrics,
    list_tickets,
    process_new_ticket,
    ticket_to_response,
)
from app.tools.kb_tools import search_knowledge_base
from app.tools.ops_tools import get_queue_capacity_summary
from app.tools.vector_store import get_vector_store


WEB_DIST_DIR = ROOT_DIR / "web" / "dist"


def _ensure_ticket_columns() -> None:
    """Safely add newly introduced AI telemetry columns to existing SQLite databases."""
    with engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(tickets)")).fetchall()}
        additions = [
            ("category_scores_json", "TEXT DEFAULT '{}'"),
            ("emotion_scores_json", "TEXT DEFAULT '{}'"),
            ("plain_english_summary", "TEXT DEFAULT ''"),
            ("models_used_json", "TEXT DEFAULT '[]'"),
        ]
        for col_name, col_def in additions:
            if cols and col_name not in cols:
                conn.execute(text(f"ALTER TABLE tickets ADD COLUMN {col_name} {col_def}"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    _ensure_ticket_columns()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    get_vector_store().index_kb_articles()
    yield


app = FastAPI(
    title="Lisso AI — Intelligent Support Ticket Classification & Routing API",
    version="2.1.0",
    description="Real local 4-model Hugging Face multi-agent triage (auto Lite/Full RAM profiles), neural RAG auto-resolution, guardrails, and workload-aware routing.",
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
    hub = get_hf_hub()
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "model_profile": hub.get_profile(),
        "device": hub.get_device_info(),
        "kb_articles_indexed": vs.kb_collection.count(),
        "feedback_corrections_indexed": vs.feedback_collection.count(),
        "neural_rag_active": vs.use_neural,
        "bundled_ui_ready": (WEB_DIST_DIR / "index.html").exists(),
    }


@app.get("/api/models/status")
def models_status() -> dict[str, Any]:
    return get_hf_hub().get_status()


@app.post("/api/models/warmup")
def warmup_models() -> dict[str, Any]:
    return get_hf_hub().warmup_all()


@app.post("/api/models/analyze")
def analyze_with_live_models(payload: ModelAnalyzeRequest) -> dict[str, Any]:
    """Live 4-model neural playground running the active Lite or Full local Hugging Face models."""
    hub = get_hf_hub()
    if not hub.is_available():
        raise HTTPException(status_code=503, detail="Local Hugging Face models are not active (LLM_PROVIDER != local_hf)")

    clf = hub.classify_ticket(payload.text)
    emo = hub.analyze_emotion(payload.text)
    kb_hits = search_knowledge_base(payload.text, top_k=2)
    summary = hub.generate_text(
        system_prompt="Explain in 1-2 short, friendly sentences what this user needs and how urgent it is.",
        user_prompt=f"Message: {payload.text}\nCategory: {clf['category']} ({clf['sub_category']})\nEmotion: {emo['top_emotion']}",
        max_new_tokens=80,
    )
    return {
        "device": hub.get_device_info(),
        "classification": clf,
        "emotion": emo,
        "kb_matches": kb_hits,
        "llm_explanation": summary,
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


# Single-server mode: serve pre-built Lisso React UI from FastAPI so 8 GB RAM laptops need ZERO Node.js/Vite process!
if (WEB_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIST_DIR / "assets")), name="assets")


@app.get("/", include_in_schema=False)
def serve_spa_root():
    index_file = WEB_DIST_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "Lisso AI API is running. Build frontend with 'npm run build --prefix web' or open /docs."}
