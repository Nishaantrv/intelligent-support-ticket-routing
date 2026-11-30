from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base
from app.db.seed import seed_database
from app.tools.crm_tools import lookup_customer_crm
from app.tools.ops_tools import (
    calculate_sla_deadline,
    check_active_outages,
    get_available_agents,
)
from app.tools.vector_store import VectorStoreManager


def _make_seeded_session(tmp_path: Path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'tools.db').as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    seed_database(db)
    return db


def test_crm_and_outage_tools(tmp_path: Path):
    db = _make_seeded_session(tmp_path)
    try:
        vip = lookup_customer_crm(db, "elena.vance@apexfintech.com")
        assert vip["found"] is True
        assert vip["tier"] == "Enterprise"
        assert vip["arr"] == 240000

        unknown = lookup_customer_crm(db, "new.user@startup.io")
        assert unknown["found"] is False
        assert unknown["tier"] == "Free"

        outages = check_active_outages(db, "Checkout returning 502 payment gateway error")
        assert len(outages) >= 1
        assert outages[0]["id"] == "INC-2026-409"
    finally:
        db.close()


def test_agent_ranking_and_sla_calculation(tmp_path: Path):
    db = _make_seeded_session(tmp_path)
    try:
        agents = get_available_agents(db, "tech-tier2", required_skills=["api", "outage", "webhooks"])
        assert len(agents) == 3
        # Kenji has the best skill match + free capacity; Diego is at 7/7 capacity and should be ranked last
        assert agents[0]["name"] == "Kenji Takahashi"
        assert agents[-1]["free_slots"] == 0

        sla_ent_p0 = calculate_sla_deadline("P0", "Enterprise")
        sla_free_p3 = calculate_sla_deadline("P3", "Free")
        assert sla_ent_p0["sla_hours"] == 1
        assert sla_free_p3["sla_hours"] == 72
    finally:
        db.close()


def test_chromadb_kb_indexing_and_retrieval(tmp_path: Path):
    kb_dir = Path(__file__).resolve().parents[1] / "data" / "kb_articles"
    vs = VectorStoreManager(persist_dir=str(tmp_path / "chroma_test"), kb_dir=str(kb_dir), use_neural_embeddings=False)
    indexed = vs.index_kb_articles()
    assert indexed >= 8

    hits = vs.search_kb("forgot password cannot log in account locked", top_k=2)
    assert len(hits) >= 1
    assert hits[0]["doc_id"] == "KB-101"
    assert hits[0]["auto_resolvable"] is True
