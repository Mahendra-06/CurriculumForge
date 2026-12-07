import logging
import math
import re
from collections import Counter
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class VectorStore:
    """Wrapper around ChromaDB with a lightweight in-memory cosine fallback."""

    def __init__(self, persist_dir: str | None = None, collection_name: str = "curriculum_library") -> None:
        settings = get_settings()
        self.persist_dir = persist_dir or settings.chroma_persist_dir
        self.collection_name = collection_name
        self.embedding_model_name = settings.embedding_model_name
        self._chroma_collection = None
        self._memory_docs: dict[str, dict[str, Any]] = {}

        try:
            import chromadb  # type: ignore

            client = chromadb.PersistentClient(path=self.persist_dir)
            self._chroma_collection = client.get_or_create_collection(name=self.collection_name)
        except Exception as exc:
            logger.info("ChromaDB unavailable (%s); using in-memory vector fallback.", exc)

    def add_chunks(
        self,
        *,
        ids: list[str],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        if not ids:
            return
        if self._chroma_collection is not None:
            self._chroma_collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
            return

        for cid, doc, meta in zip(ids, documents, metadatas, strict=True):
            self._memory_docs[cid] = {"text": doc, "metadata": meta}

    def delete_by_document(self, document_id: str) -> None:
        if self._chroma_collection is not None:
            self._chroma_collection.delete(where={"document_id": document_id})
            return

        to_delete = [
            cid
            for cid, item in self._memory_docs.items()
            if item["metadata"].get("document_id") == document_id
        ]
        for cid in to_delete:
            self._memory_docs.pop(cid, None)

    def query(
        self,
        *,
        query_text: str,
        top_k: int = 8,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if self._chroma_collection is not None:
            kwargs: dict[str, Any] = {"query_texts": [query_text], "n_results": top_k}
            if where:
                kwargs["where"] = where
            res = self._chroma_collection.query(**kwargs)
            ids = (res.get("ids") or [[]])[0]
            docs = (res.get("documents") or [[]])[0]
            metas = (res.get("metadatas") or [[]])[0]
            dists = (res.get("distances") or [[]])[0]
            return [
                {
                    "id": cid,
                    "text": doc,
                    "metadata": meta or {},
                    "score": max(0.0, 1.0 - float(dist)) if dist is not None else 0.5,
                }
                for cid, doc, meta, dist in zip(ids, docs, metas, dists, strict=False)
            ]

        # Cosine similarity over term-frequency vectors for fallback/test environments
        q_counts = Counter(_tokenize(query_text))
        q_norm = math.sqrt(sum(v * v for v in q_counts.values())) or 1.0
        scored: list[dict[str, Any]] = []
        for cid, item in self._memory_docs.items():
            meta = item["metadata"]
            if where and any(meta.get(k) != v for k, v in where.items()):
                continue
            d_counts = Counter(_tokenize(item["text"]))
            d_norm = math.sqrt(sum(v * v for v in d_counts.values())) or 1.0
            dot = sum(q_counts[t] * d_counts[t] for t in q_counts)
            score = dot / (q_norm * d_norm)
            scored.append({"id": cid, "text": item["text"], "metadata": meta, "score": score})

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]


_default_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    global _default_store
    if _default_store is None:
        _default_store = VectorStore()
    return _default_store
