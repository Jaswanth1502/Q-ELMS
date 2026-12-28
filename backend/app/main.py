"""FastAPI application entry point."""

import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import register_error_handlers

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = FastAPI(
        title="Q-ELMS API",
        version="1.0.0",
        description="Quantum Election Logistics Management System. All election data is synthetic and "
        "all quantum circuits run on a simulator.",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )
    register_error_handlers(app)

    @app.get(f"{API_PREFIX}/health", tags=["Health"])
    def health(db: Session = Depends(get_db)) -> dict:
        postgis = db.scalar(text("SELECT postgis_lib_version()"))
        return {"status": "ok", "database": "connected", "postgis": postgis}

    app.include_router(api_router, prefix=API_PREFIX)
    return app


app = create_app()
