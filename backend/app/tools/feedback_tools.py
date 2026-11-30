from app.tools.vector_store import get_vector_store


def record_feedback_memory(
    *,
    feedback_id: str,
    subject: str,
    redacted_body: str,
    original_category: str,
    final_category: str,
    final_priority: str,
    final_queue: str,
    notes: str = "",
) -> None:
    """Persist human override into ChromaDB so future triage agents learn from corrections."""
    get_vector_store().add_feedback_correction(
        feedback_id=feedback_id,
        subject=subject,
        redacted_body=redacted_body,
        original_category=original_category,
        final_category=final_category,
        final_priority=final_priority,
        final_queue=final_queue,
        notes=notes,
    )
