"""Seed the reference library with open-licensed sample syllabi and skill frameworks."""

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import ReferenceDocument
from app.services.retrieval_service import ingest_document

SEED_DOCS = [
    {
        "title": "Open Applied Machine Learning Syllabus (CC-BY-4.0)",
        "filename": "open_ml_syllabus.md",
        "subject": "machine-learning",
        "level": "intermediate",
        "license": "CC-BY-4.0",
        "content": (
            "# Supervised Learning & Feature Engineering\n"
            "Linear regression, logistic regression, decision trees, gradient boosting, "
            "feature scaling, missing-value imputation, and train/validation/test splits.\n\n"
            "# Model Evaluation & Deployment\n"
            "Cross-validation, precision-recall curves, ROC-AUC, model serialization, "
            "REST inference APIs with FastAPI, and monitoring prediction drift in production.\n"
        ),
    },
    {
        "title": "Cloud-Native DevOps & Kubernetes Competency Framework (CC-BY-4.0)",
        "filename": "cloud_devops_framework.md",
        "subject": "devops",
        "level": "beginner",
        "license": "CC-BY-4.0",
        "content": (
            "# Containers & CI/CD Automation\n"
            "Containerizing applications with multi-stage builds, environment configuration, "
            "automated linting, unit testing, and continuous integration workflows.\n\n"
            "# Orchestration & Observability\n"
            "Deployments, services, health probes, structured JSON logging, metrics, and rollbacks.\n"
        ),
    },
]


def main() -> None:
    with SessionLocal() as db:
        for item in SEED_DOCS:
            existing = db.scalar(
                select(ReferenceDocument).where(ReferenceDocument.title == item["title"])
            )
            if existing is not None:
                print(f"Already seeded: {item['title']}")
                continue
            doc = ingest_document(
                db,
                title=item["title"],
                filename=item["filename"],
                file_bytes=item["content"].encode("utf-8"),
                subject=item["subject"],
                level=item["level"],
                license_name=item["license"],
                uploaded_by=None,
            )
            print(f"Seeded {doc.id}: {doc.title}")


if __name__ == "__main__":
    main()
