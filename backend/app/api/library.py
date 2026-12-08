from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models import ReferenceDocument, User
from app.services.retrieval_service import (
    delete_reference_document,
    ingest_document,
    search_library,
)
from app.services.vector_store import VectorStore, get_vector_store
from app.services.web_search_service import search_external_sources

router = APIRouter(prefix="/library", tags=["library"])


class ReferenceDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    type: str
    license: str
    subject: str
    level: str
    status: str
    created_at: datetime


class LibrarySearchResult(BaseModel):
    chunk_id: str
    source_id: str
    document_id: str
    document_title: str
    license: str
    score: float
    text: str


class LibrarySearchResponse(BaseModel):
    query: str
    results: list[LibrarySearchResult]


class WebSearchResult(BaseModel):
    source_id: str
    title: str
    url: str
    snippet: str
    source_type: str


class WebSearchResponse(BaseModel):
    query: str
    results: list[WebSearchResult]


@router.get("/documents", response_model=list[ReferenceDocumentResponse])
def list_documents(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReferenceDocumentResponse]:
    """List all indexed reference documents in the library."""
    docs = db.scalars(select(ReferenceDocument).order_by(ReferenceDocument.created_at.desc())).all()
    return [ReferenceDocumentResponse.model_validate(d) for d in docs]


@router.post("/documents", response_model=ReferenceDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    subject: str = Form(default="general"),
    level: str = Form(default="all"),
    license: str = Form(default="CC-BY-4.0"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    vector_store: VectorStore = Depends(get_vector_store),
) -> ReferenceDocumentResponse:
    """Upload, extract, chunk, embed, and index a reference document."""
    raw_bytes = await file.read()
    doc = ingest_document(
        db,
        title=title,
        filename=file.filename or "document.txt",
        file_bytes=raw_bytes,
        subject=subject,
        level=level,
        license_name=license,
        uploaded_by=current_user.id,
        vector_store=vector_store,
    )
    return ReferenceDocumentResponse.model_validate(doc)


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_document(
    doc_id: str,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    vector_store: VectorStore = Depends(get_vector_store),
) -> None:
    """Delete a reference document and its indexed chunks."""
    doc = db.get(ReferenceDocument, doc_id)
    if doc is None:
        raise AppError("document_not_found", "Reference document not found", status_code=404)
    delete_reference_document(db, doc, vector_store=vector_store)


@router.get("/search", response_model=LibrarySearchResponse)
def search_documents(
    q: str = Query(..., min_length=2, max_length=200),
    top_k: int = Query(default=6, ge=1, le=20),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    vector_store: VectorStore = Depends(get_vector_store),
) -> LibrarySearchResponse:
    """Semantic search over indexed reference materials."""
    results = search_library(db, query=q, top_k=top_k, vector_store=vector_store)
    return LibrarySearchResponse(
        query=q,
        results=[LibrarySearchResult(**r) for r in results],
    )


@router.get("/web-search", response_model=WebSearchResponse)
async def search_web_sources(
    q: str = Query(..., min_length=2, max_length=200),
    max_results: int = Query(default=5, ge=1, le=10),
    _current_user: User = Depends(get_current_user),
) -> WebSearchResponse:
    """Live external web search for industry-aligned syllabi, skills, and references."""
    results = await search_external_sources(q, max_results=max_results)
    return WebSearchResponse(
        query=q,
        results=[WebSearchResult(**r) for r in results],
    )
