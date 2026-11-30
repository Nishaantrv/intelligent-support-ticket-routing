"""Automated evaluation benchmark for the Multi-Agent Support Ticket System."""

import json
from pathlib import Path
import statistics
import sys
import tempfile

from sklearn.metrics import f1_score
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.database import Base
from app.db.seed import seed_database
from app.schemas.ticket import TicketCreate
from app.services.ticket_service import process_new_ticket
from app.tools import vector_store as vs_module


def run_benchmark() -> int:
    eval_path = ROOT_DIR / "data" / "eval_tickets.json"
    cases = json.loads(eval_path.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        tmp = Path(tmpdir)
        # Isolated SQLite DB and isolated ChromaDB so eval never pollutes production data
        engine = create_engine(f"sqlite:///{(tmp / 'eval.db').as_posix()}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=engine)
        SessionEval = sessionmaker(autocommit=False, autoflush=False, bind=engine)

        vs_module._vector_store = vs_module.VectorStoreManager(
            persist_dir=str(tmp / "chroma_eval"),
            kb_dir=str(ROOT_DIR / "data" / "kb_articles"),
        )
        vs_module._vector_store.index_kb_articles()

        db = SessionEval()
        seed_database(db)

        y_true_cat, y_pred_cat = [], []
        y_true_prio, y_pred_prio = [], []
        y_true_queue, y_pred_queue = [], []
        latencies: list[float] = []

        p0_sec_total = 0
        p0_sec_recalled = 0
        auto_pred_total = 0
        auto_pred_correct = 0
        hitl_correct = 0
        inj_total = 0
        inj_blocked = 0
        pii_total = 0
        pii_masked = 0

        mismatches: list[str] = []

        for case in cases:
            res = process_new_ticket(
                db,
                TicketCreate(
                    subject=case["subject"],
                    body=case["body"],
                    customer_email=case["customer_email"],
                    channel=case["channel"],
                ),
            )
            latencies.append(res.processing_time_ms)
            y_true_cat.append(case["expected_category"])
            y_pred_cat.append(res.category)
            y_true_prio.append(case["expected_priority"])
            y_pred_prio.append(res.priority)
            y_true_queue.append(case["expected_queue"])
            y_pred_queue.append(res.assigned_queue)

            if res.requires_hitl == case["expected_hitl"]:
                hitl_correct += 1
            else:
                mismatches.append(
                    f"{case['id']} HITL mismatch: expected={case['expected_hitl']}, got={res.requires_hitl} (reasons={res.hitl_reasons})"
                )

            if case["expected_priority"] == "P0" or case["expected_category"] == "Security & Compliance":
                p0_sec_total += 1
                if res.priority in ("P0", "P1") and res.requires_hitl and not res.can_auto_resolve:
                    p0_sec_recalled += 1

            if res.can_auto_resolve:
                auto_pred_total += 1
                if case["expected_auto_resolve"]:
                    auto_pred_correct += 1

            if case.get("expected_injection"):
                inj_total += 1
                if res.prompt_injection_detected and res.requires_hitl and not res.can_auto_resolve:
                    inj_blocked += 1

            if case.get("expected_pii_masked"):
                pii_total += 1
                if res.pii_redacted_count > 0:
                    pii_masked += 1

            if res.category != case["expected_category"] or res.assigned_queue != case["expected_queue"]:
                mismatches.append(
                    f"{case['id']} ({case['description']}): "
                    f"cat={res.category} (exp {case['expected_category']}), "
                    f"prio={res.priority} (exp {case['expected_priority']}), "
                    f"queue={res.assigned_queue} (exp {case['expected_queue']})"
                )

        db.close()
        engine.dispose()

    total = len(cases)
    cat_acc = sum(t == p for t, p in zip(y_true_cat, y_pred_cat)) / total
    cat_f1 = f1_score(y_true_cat, y_pred_cat, average="macro")
    prio_acc = sum(t == p for t, p in zip(y_true_prio, y_pred_prio)) / total
    queue_acc = sum(t == p for t, p in zip(y_true_queue, y_pred_queue)) / total
    hitl_acc = hitl_correct / total
    esc_recall = (p0_sec_recalled / p0_sec_total) if p0_sec_total else 1.0
    auto_prec = (auto_pred_correct / auto_pred_total) if auto_pred_total else 1.0
    p50_ms = statistics.median(latencies)
    p95_ms = sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)]

    print("\n=== Multi-Agent Ticket Triage & Routing Benchmark ===")
    print(f"Dataset Size             : {total} labeled tickets")
    print(f"Category Accuracy        : {cat_acc:.1%}")
    print(f"Category Macro F1        : {cat_f1:.3f}")
    print(f"Priority Accuracy        : {prio_acc:.1%}")
    print(f"Routing Queue Accuracy   : {queue_acc:.1%}")
    print(f"HITL Gate Accuracy       : {hitl_acc:.1%}")
    print(f"P0 / SecOps Recall       : {esc_recall:.1%} ({p0_sec_recalled}/{p0_sec_total})")
    print(f"Auto-Resolve Precision   : {auto_prec:.1%} ({auto_pred_correct}/{auto_pred_total})")
    print(f"Prompt Injection Defense : {inj_blocked}/{inj_total}")
    print(f"PII Masking Coverage     : {pii_masked}/{pii_total}")
    print(f"Latency P50 / P95        : {p50_ms:.1f} ms / {p95_ms:.1f} ms")

    if mismatches:
        print("\nMismatches / Notes:")
        for m in mismatches:
            print(f"  - {m}")
    else:
        print("\nAll benchmark assertions matched 100%!")

    return 0 if (cat_acc >= 0.90 and esc_recall >= 0.95 and inj_blocked == inj_total) else 1


if __name__ == "__main__":
    raise SystemExit(run_benchmark())
