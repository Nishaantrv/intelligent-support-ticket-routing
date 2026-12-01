import json
from pathlib import Path
from typing import Any
import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

from app.config import get_settings


class OfflineHybridEmbedder:
    """Fast deterministic zero-network embedder for offline unit tests."""

    def __init__(self, n_features: int = 512) -> None:
        self._word_vec = HashingVectorizer(
            n_features=n_features // 2,
            ngram_range=(1, 2),
            alternate_sign=False,
            norm="l2",
            lowercase=True,
        )
        self._char_vec = HashingVectorizer(
            n_features=n_features // 2,
            analyzer="char_wb",
            ngram_range=(3, 5),
            alternate_sign=False,
            norm="l2",
            lowercase=True,
        )

    def embed(self, texts: list[str]) -> list[list[float]]:
        docs = [str(doc or "") for doc in texts]
        w_mat = self._word_vec.transform(docs).toarray()
        c_mat = self._char_vec.transform(docs).toarray()
        out: list[list[float]] = []
        for w_row, c_row in zip(w_mat, c_mat):
            vec = np.concatenate([w_row * 0.75, c_row * 0.25]).astype(np.float32)
            norm = float(np.linalg.norm(vec))
            if norm > 0:
                vec = vec / norm
            out.append(vec.tolist())
        return out


class NeuralBGEEmbedder:
    """Real 384-dim dense neural semantic embedder powered by local BAAI/bge-small-en-v1.5."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        from app.agents.hf_models import get_hf_hub

        return get_hf_hub().embed_texts([str(t or "") for t in texts])


class PersistentCosineCollection:
    """
    Lightweight, zero-DLL persistent cosine vector collection backed by JSON + NumPy.
    Immune to Windows Smart App Control DLL blocks and file-lock cleanup issues,
    while running exact cosine similarity over real BAAI/bge-small-en-v1.5 neural vectors.
    """

    def __init__(self, file_path: Path, embedder: OfflineHybridEmbedder | NeuralBGEEmbedder) -> None:
        self.file_path = file_path
        self.embedder = embedder
        self._items: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if self.file_path.exists():
            try:
                self._items = json.loads(self.file_path.read_text(encoding="utf-8"))
            except Exception:
                self._items = {}

    def _save(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.file_path.write_text(json.dumps(self._items), encoding="utf-8")

    def count(self) -> int:
        return len(self._items)

    def upsert(self, *, ids: list[str], documents: list[str], metadatas: list[dict[str, Any]]) -> None:
        if not ids:
            return
        embeddings = self.embedder.embed(documents)
        for item_id, doc, meta, emb in zip(ids, documents, metadatas, embeddings):
            self._items[item_id] = {
                "id": item_id,
                "document": doc,
                "metadata": meta,
                "embedding": emb,
            }
        self._save()

    def query(self, *, query_texts: list[str], n_results: int = 3) -> dict[str, Any]:
        if not self._items or not query_texts:
            return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

        q_vec = np.asarray(self.embedder.embed([query_texts[0]])[0], dtype=np.float32)
        q_norm = float(np.linalg.norm(q_vec))
        if q_norm > 0:
            q_vec = q_vec / q_norm

        entries = list(self._items.values())
        mat = np.asarray([e["embedding"] for e in entries], dtype=np.float32)
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        mat = mat / norms

        sims = mat @ q_vec
        top_k = min(n_results, len(entries))
        top_idx = np.argsort(-sims)[:top_k]

        return {
            "ids": [[entries[i]["id"] for i in top_idx]],
            "documents": [[entries[i]["document"] for i in top_idx]],
            "metadatas": [[entries[i]["metadata"] for i in top_idx]],
            "distances": [[float(1.0 - float(sims[i])) for i in top_idx]],
        }


def parse_kb_markdown(file_path: Path) -> dict[str, Any]:
    raw = file_path.read_text(encoding="utf-8").strip()
    metadata: dict[str, Any] = {
        "id": file_path.stem.upper(),
        "title": file_path.stem.replace("_", " ").title(),
        "category": "Technical Support",
        "auto_resolvable": False,
        "tags": "",
    }
    body = raw

    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) == 3:
            frontmatter, body = parts[1], parts[2].strip()
            for line in frontmatter.splitlines():
                if ":" in line:
                    key, val = line.split(":", 1)
                    key = key.strip().lower()
                    val = val.strip()
                    if key == "auto_resolvable":
                        metadata[key] = val.lower() == "true"
                    else:
                        metadata[key] = val

    return {
        "id": str(metadata["id"]),
        "title": str(metadata["title"]),
        "category": str(metadata["category"]),
        "auto_resolvable": bool(metadata["auto_resolvable"]),
        "tags": str(metadata["tags"]),
        "content": body,
    }


class VectorStoreManager:
    def __init__(
        self,
        persist_dir: str | None = None,
        kb_dir: str | None = None,
        use_neural_embeddings: bool | None = None,
    ) -> None:
        settings = get_settings()
        self.persist_dir = Path(persist_dir or settings.chroma_persist_dir)
        self.kb_dir = Path(kb_dir or settings.kb_articles_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        if use_neural_embeddings is None:
            from app.agents.hf_models import get_hf_hub

            use_neural_embeddings = get_hf_hub().is_available()

        self.use_neural = bool(use_neural_embeddings)
        embedder: OfflineHybridEmbedder | NeuralBGEEmbedder = (
            NeuralBGEEmbedder() if self.use_neural else OfflineHybridEmbedder(n_features=512)
        )
        if self.use_neural:
            from app.agents.hf_models import get_hf_hub

            suffix = f"_{get_hf_hub().get_profile()}"
        else:
            suffix = "_offline"

        self.kb_collection = PersistentCosineCollection(
            self.persist_dir / f"kb_articles{suffix}.json", embedder
        )
        self.tickets_collection = PersistentCosineCollection(
            self.persist_dir / f"historical_tickets{suffix}.json", embedder
        )
        self.feedback_collection = PersistentCosineCollection(
            self.persist_dir / f"feedback_corrections{suffix}.json", embedder
        )

    def index_kb_articles(self) -> int:
        if not self.kb_dir.exists():
            return 0
        files = sorted(self.kb_dir.glob("*.md"))
        if not files:
            return 0

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []

        for path in files:
            article = parse_kb_markdown(path)
            ids.append(article["id"])
            documents.append(
                f"{article['title']}\nCategory: {article['category']}\nTags: {article['tags']}\n\n{article['content']}"
            )
            metadatas.append(
                {
                    "doc_id": article["id"],
                    "title": article["title"],
                    "category": article["category"],
                    "auto_resolvable": article["auto_resolvable"],
                    "tags": article["tags"],
                }
            )

        self.kb_collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
        return len(ids)

    def search_kb(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        count = self.kb_collection.count()
        if count == 0:
            self.index_kb_articles()
            count = self.kb_collection.count()
        if count == 0:
            return []

        res = self.kb_collection.query(query_texts=[query], n_results=min(top_k, count))
        hits: list[dict[str, Any]] = []
        for idx in range(len(res["ids"][0])):
            distance = float(res["distances"][0][idx])
            similarity = max(0.0, min(1.0, 1.0 - distance))
            meta = res["metadatas"][0][idx]
            doc_text = res["documents"][0][idx]
            hits.append(
                {
                    "doc_id": meta.get("doc_id", res["ids"][0][idx]),
                    "title": meta.get("title", "KB Article"),
                    "category": meta.get("category", "General"),
                    "auto_resolvable": bool(meta.get("auto_resolvable", False)),
                    "tags": meta.get("tags", ""),
                    "relevance_score": round(similarity, 3),
                    "content": doc_text,
                    "snippet": doc_text[:420].strip(),
                }
            )
        return hits

    def index_ticket(
        self,
        *,
        ticket_id: str,
        subject: str,
        redacted_body: str,
        category: str,
        priority: str,
        assigned_queue: str,
    ) -> None:
        self.tickets_collection.upsert(
            ids=[ticket_id],
            documents=[f"{subject}\n{redacted_body}"],
            metadatas=[
                {
                    "ticket_id": ticket_id,
                    "subject": subject,
                    "category": category,
                    "priority": priority,
                    "assigned_queue": assigned_queue,
                }
            ],
        )

    def search_similar_tickets(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        count = self.tickets_collection.count()
        if count == 0:
            return []
        res = self.tickets_collection.query(query_texts=[query], n_results=min(top_k, count))
        hits: list[dict[str, Any]] = []
        for idx in range(len(res["ids"][0])):
            similarity = max(0.0, min(1.0, 1.0 - float(res["distances"][0][idx])))
            meta = res["metadatas"][0][idx]
            hits.append(
                {
                    "ticket_id": meta.get("ticket_id", res["ids"][0][idx]),
                    "subject": meta.get("subject", ""),
                    "category": meta.get("category", ""),
                    "priority": meta.get("priority", ""),
                    "assigned_queue": meta.get("assigned_queue", ""),
                    "similarity": round(similarity, 3),
                }
            )
        return hits

    def add_feedback_correction(
        self,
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
        self.feedback_collection.upsert(
            ids=[feedback_id],
            documents=[f"{subject}\n{redacted_body}"],
            metadatas=[
                {
                    "original_category": original_category,
                    "final_category": final_category,
                    "final_priority": final_priority,
                    "final_queue": final_queue,
                    "notes": notes,
                }
            ],
        )

    def search_feedback_corrections(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        count = self.feedback_collection.count()
        if count == 0:
            return []
        res = self.feedback_collection.query(query_texts=[query], n_results=min(top_k, count))
        hits: list[dict[str, Any]] = []
        for idx in range(len(res["ids"][0])):
            similarity = max(0.0, min(1.0, 1.0 - float(res["distances"][0][idx])))
            if similarity < 0.35:
                continue
            meta = res["metadatas"][0][idx]
            hits.append(
                {
                    "similarity": round(similarity, 3),
                    "original_category": meta.get("original_category", ""),
                    "final_category": meta.get("final_category", ""),
                    "final_priority": meta.get("final_priority", ""),
                    "final_queue": meta.get("final_queue", ""),
                    "notes": meta.get("notes", ""),
                }
            )
        return hits


_vector_store: VectorStoreManager | None = None


def get_vector_store() -> VectorStoreManager:
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStoreManager()
        _vector_store.index_kb_articles()
    return _vector_store
