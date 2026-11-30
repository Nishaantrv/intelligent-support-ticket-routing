from pathlib import Path
from typing import Any
import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from sklearn.feature_extraction.text import HashingVectorizer

from app.config import get_settings


class OfflineHybridEmbeddingFunction(EmbeddingFunction[Documents]):
    """
    Deterministic, zero-network hybrid word + char-ngram embedding function for ChromaDB.
    Guarantees reliable local & CI execution without downloading external weights.
    """

    def __init__(self, n_features: int = 512) -> None:
        self._n_features = n_features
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

    @staticmethod
    def name() -> str:
        return "offline_hybrid_hashing_v1"

    def get_config(self) -> dict[str, Any]:
        return {"n_features": self._n_features}

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> "OfflineHybridEmbeddingFunction":
        return OfflineHybridEmbeddingFunction(n_features=int(config.get("n_features", 512)))

    def __call__(self, input: Documents) -> Embeddings:
        docs = [str(doc or "") for doc in input]
        w_mat = self._word_vec.transform(docs).toarray()
        c_mat = self._char_vec.transform(docs).toarray()
        embeddings: Embeddings = []
        for w_row, c_row in zip(w_mat, c_mat):
            combined = list((w_row * 0.75).astype(float)) + list((c_row * 0.25).astype(float))
            norm = sum(x * x for x in combined) ** 0.5
            if norm > 0:
                combined = [x / norm for x in combined]
            embeddings.append(combined)
        return embeddings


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
    def __init__(self, persist_dir: str | None = None, kb_dir: str | None = None) -> None:
        settings = get_settings()
        self.persist_dir = Path(persist_dir or settings.chroma_persist_dir)
        self.kb_dir = Path(kb_dir or settings.kb_articles_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.embedding_fn = OfflineHybridEmbeddingFunction(n_features=512)
        self.client = chromadb.PersistentClient(path=str(self.persist_dir))

        self.kb_collection = self.client.get_or_create_collection(
            name="kb_articles",
            embedding_function=self.embedding_fn,
            metadata={"hnsw:space": "cosine"},
        )
        self.tickets_collection = self.client.get_or_create_collection(
            name="historical_tickets",
            embedding_function=self.embedding_fn,
            metadata={"hnsw:space": "cosine"},
        )
        self.feedback_collection = self.client.get_or_create_collection(
            name="feedback_corrections",
            embedding_function=self.embedding_fn,
            metadata={"hnsw:space": "cosine"},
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
            if similarity < 0.25:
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
