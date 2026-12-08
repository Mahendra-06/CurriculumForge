from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import ReferenceChunk, ReferenceDocument
from app.services.chunking import chunk_text, extract_text_from_bytes
from app.services.vector_store import VectorStore, get_vector_store


def ingest_document(
    db: Session,
    *,
    title: str,
    filename: str,
    file_bytes: bytes,
    subject: str,
    level: str,
    license_name: str,
    uploaded_by: str | None,
    vector_store: VectorStore | None = None,
) -> ReferenceDocument:
    """Extract, chunk, embed, and store a reference document in SQLite and VectorStore."""
    store = vector_store or get_vector_store()
    settings = get_settings()

    text = extract_text_from_bytes(filename, file_bytes)
    chunks = chunk_text(text, document_title=title)

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "text"
    doc = ReferenceDocument(
        title=title.strip(),
        type=ext,
        license=license_name.strip(),
        subject=subject.strip().lower(),
        level=level.strip().lower(),
        uploaded_by=uploaded_by,
        status="indexed",
    )
    db.add(doc)
    db.flush()

    ids: list[str] = []
    docs: list[str] = []
    metas: list[dict[str, Any]] = []

    for chunk in chunks:
        emb_id = f"{doc.id}:{chunk.chunk_no}"
        db.add(
            ReferenceChunk(
                document_id=doc.id,
                chunk_no=chunk.chunk_no,
                text=chunk.text,
                section_heading=chunk.section_heading,
                embedding_id=emb_id,
                embedding_model=settings.embedding_model_name,
            )
        )
        ids.append(emb_id)
        docs.append(chunk.text)
        metas.append(
            {
                "document_id": doc.id,
                "document_title": doc.title,
                "subject": doc.subject,
                "level": doc.level,
                "license": doc.license,
            }
        )

    store.add_chunks(ids=ids, documents=docs, metadatas=metas)
    db.commit()
    db.refresh(doc)
    return doc


def delete_reference_document(
    db: Session,
    doc: ReferenceDocument,
    vector_store: VectorStore | None = None,
) -> None:
    """Delete a reference document from both VectorStore and SQLite."""
    store = vector_store or get_vector_store()
    store.delete_by_document(doc.id)
    db.delete(doc)
    db.commit()


def search_library(
    db: Session,
    *,
    query: str,
    top_k: int = 6,
    vector_store: VectorStore | None = None,
) -> list[dict[str, Any]]:
    """Semantic search over the reference library with diversity re-ranking."""
    store = vector_store or get_vector_store()
    raw_hits = store.query(query_text=query, top_k=top_k * 2)
    if not raw_hits:
        return []

    # Re-rank for diversity: at most 2 chunks per document_id
    doc_counts: dict[str, int] = {}
    results: list[dict[str, Any]] = []
    for hit in raw_hits:
        meta = hit.get("metadata") or {}
        doc_id = meta.get("document_id", "")
        if doc_counts.get(doc_id, 0) >= 2:
            continue
        doc_counts[doc_id] = doc_counts.get(doc_id, 0) + 1

        chunk_row = db.scalar(select(ReferenceChunk).where(ReferenceChunk.embedding_id == hit["id"]))
        results.append(
            {
                "chunk_id": chunk_row.id if chunk_row else hit["id"],
                "source_id": hit["id"],
                "document_id": doc_id,
                "document_title": meta.get("document_title", "Reference"),
                "license": meta.get("license", ""),
                "score": round(float(hit.get("score", 0.0)), 4),
                "text": hit["text"],
            }
        )
        if len(results) >= top_k:
            break
    return results


def retrieve_for_course(
    db: Session,
    course_data: dict[str, Any],
    vector_store: VectorStore | None = None,
) -> list[dict[str, Any]]:
    """Retrieve top reference chunks for a course during generation."""
    title = course_data.get("title", "")
    level = course_data.get("level", "")
    focus = course_data.get("industry_focus", "")
    query = f"{title} {level} {focus}".strip()
    try:
        return search_library(db, query=query, top_k=6, vector_store=vector_store)
    except Exception:
        return []


async def retrieve_hybrid_context(
    db: Session,
    course_data: dict[str, Any],
    vector_store: VectorStore | None = None,
    include_web: bool = True,
) -> list[dict[str, Any]]:
    """Combine local ChromaDB chunks with live external web search results."""
    local_hits = retrieve_for_course(db, course_data, vector_store=vector_store)
    if not include_web:
        return local_hits

    from app.services.web_search_service import search_external_sources

    title = course_data.get("title", "")
    focus = course_data.get("industry_focus", "")
    web_query = f"{title} {focus} industry skills syllabus curriculum".strip()
    web_hits = await search_external_sources(web_query, max_results=4)

    normalized_web = [
        {
            "source_id": w["source_id"],
            "document_title": w["title"],
            "url": w["url"],
            "license": "external_web",
            "score": 0.8,
            "text": f"[{w['title']} ({w['url']})] {w['snippet']}",
        }
        for w in web_hits
    ]
    return local_hits + normalized_web
