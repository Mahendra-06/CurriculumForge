import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.briefs import router as briefs_router
from app.api.classroom import router as classroom_router
from app.api.courses import router as courses_router
from app.api.export_share import router as export_share_router
from app.api.generation import router as generation_router
from app.api.health import router as health_router
from app.api.library import router as library_router
from app.api.studio_tools import router as studio_tools_router
from app.api.versions import router as versions_router
from app.core.config import get_settings
from app.core.database import Base, engine
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.services.metrics import setup_metrics

settings = get_settings()
configure_logging()


def create_app() -> FastAPI:
    """Application factory for the Automated Curriculum Design System API."""
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        redoc_url="/api/v1/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_ctx.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_ctx.reset(token)

    Base.metadata.create_all(bind=engine)
    from app.services.classroom_service import migrate_classrooms_multi_owner

    migrate_classrooms_multi_owner(engine)
    register_exception_handlers(app)

    app.include_router(health_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(briefs_router, prefix="/api/v1")
    app.include_router(courses_router, prefix="/api/v1")
    app.include_router(generation_router, prefix="/api/v1")
    app.include_router(versions_router, prefix="/api/v1")
    app.include_router(library_router, prefix="/api/v1")
    app.include_router(export_share_router, prefix="/api/v1")
    app.include_router(classroom_router, prefix="/api/v1")
    app.include_router(studio_tools_router, prefix="/api/v1")
    setup_metrics(app)
    return app


app = create_app()
