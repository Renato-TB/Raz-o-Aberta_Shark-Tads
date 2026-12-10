"""Ponto de entrada FastAPI da aplicação Razão Aberta."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.v1.router import router as api_v1_router
from .core.config import FRONTEND_DIR, settings
from .core.exceptions import DomainError
from .infrastructure.db.database import apply_schema, db_session
from .infrastructure.db.seed import seed_database


def initialize_app_database() -> None:
    """Garante criação do schema e seed inicial no primeiro boot."""
    with db_session() as conn:
        apply_schema(conn)
        seed_database(conn, carregar_demo=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_app_database()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Copiloto Contábil da Reforma Tributária — Partidas Dobradas, CBS/IBS (RFB) e Radar do Simples.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["x-warning-dados-simulados"],
    )

    @app.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    app.include_router(api_v1_router, prefix="/api/v1")

    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        async def serve_index():
            return FileResponse(str(FRONTEND_DIR / "index.html"))

    return app


app = create_app()
