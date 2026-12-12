from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.main import create_app
from app.models import ReferenceChunk
from app.services.vector_store import VectorStore, get_vector_store


def test_library_upload_search_and_delete(db_session: Session) -> None:
    app = create_app()
    # Force clean in-memory vector store for isolated test
    test_store = VectorStore(persist_dir="./tmp_test_chroma", collection_name="test_lib")
    test_store._chroma_collection = None

    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_vector_store] = lambda: test_store

    sample_doc = (
        b"# Machine Learning Foundations\n"
        b"Supervised learning uses labeled datasets to train regression and classification models.\n\n"
        b"# Model Evaluation\n"
        b"Cross-validation, precision, recall, and ROC-AUC measure generalization on unseen data.\n"
    )

    with TestClient(app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "lib@example.com", "password": "Password123!", "name": "Librarian"},
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Upload document
        up = client.post(
            "/api/v1/library/documents",
            headers=headers,
            files={"file": ("ml_guide.md", sample_doc, "text/markdown")},
            data={
                "title": "ML Engineering Guide",
                "subject": "machine-learning",
                "level": "intermediate",
                "license": "CC-BY-4.0",
            },
        )
        assert up.status_code == 201
        doc_id = up.json()["id"]
        assert up.json()["status"] == "indexed"

        # List documents
        docs = client.get("/api/v1/library/documents", headers=headers)
        assert docs.status_code == 200
        assert len(docs.json()) == 1

        # Semantic search
        search = client.get("/api/v1/library/search?q=cross-validation+classification", headers=headers)
        assert search.status_code == 200
        results = search.json()["results"]
        assert len(results) >= 1
        assert results[0]["document_id"] == doc_id

        # Delete document removes SQLite chunks and vector store entries
        dele = client.delete(f"/api/v1/library/documents/{doc_id}", headers=headers)
        assert dele.status_code == 204

        remaining_chunks = db_session.scalars(
            select(ReferenceChunk).where(ReferenceChunk.document_id == doc_id)
        ).all()
        assert len(remaining_chunks) == 0
        assert len(test_store._memory_docs) == 0


def test_web_search_endpoint_with_mock(client: TestClient, monkeypatch) -> None:
    async def _fake_search(query: str, max_results: int = 5):
        return [
            {
                "source_id": "web:1",
                "title": f"Industry Guide for {query}",
                "url": "https://example.org/syllabus",
                "snippet": "Core industry competencies and practical labs.",
                "source_type": "web_verified",
            }
        ]

    monkeypatch.setattr("app.api.library.search_external_sources", _fake_search)

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "web@example.com", "password": "Password123!", "name": "Web Tester"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    res = client.get("/api/v1/library/web-search?q=MLOps", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["query"] == "MLOps"
    assert len(data["results"]) == 1
    assert data["results"][0]["url"] == "https://example.org/syllabus"


def test_web_search_cloud_fallback_when_duckduckgo_blocked(client: TestClient, monkeypatch) -> None:
    from app.services import web_search_service

    web_search_service._web_cache.clear()

    async def _blocked_ddg(query: str, max_results: int, timeout: int):
        return []

    async def _wiki_ok(query: str, max_results: int, timeout: int):
        return [
            {
                "source_id": "web:1",
                "title": "Computer network — Wikipedia",
                "url": "https://en.wikipedia.org/wiki/Computer_network",
                "snippet": "A computer network is a set of computers sharing resources.",
                "source_type": "web_verified",
            }
        ]

    async def _oa_ok(query: str, max_results: int, timeout: int):
        return [
            {
                "source_id": "web:2",
                "title": "Computer Networks: A Systems Approach",
                "url": "https://openalex.org/W12345",
                "snippet": "Elsevier · 2022 · Cited by 500",
                "source_type": "web_verified",
            }
        ]

    async def _ddg_instant_empty(query: str, max_results: int, timeout: int):
        return []

    monkeypatch.setattr(web_search_service, "_search_duckduckgo_html", _blocked_ddg)
    monkeypatch.setattr(web_search_service, "_search_wikipedia", _wiki_ok)
    monkeypatch.setattr(web_search_service, "_search_openalex", _oa_ok)
    monkeypatch.setattr(web_search_service, "_search_ddg_instant", _ddg_instant_empty)

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "cloudweb@example.com", "password": "Password123!", "name": "Cloud Tester"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    res = client.get("/api/v1/library/web-search?q=Computer+networks", headers=headers)
    assert res.status_code == 200
    items = res.json()["results"]
    assert len(items) == 2
    assert items[0]["source_id"] == "web:1"
    assert items[1]["source_id"] == "web:2"
    assert items[0]["url"] == "https://en.wikipedia.org/wiki/Computer_network"
