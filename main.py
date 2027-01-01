"""MediSense AI FastAPI application entry point."""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.routes import health, reports, settings as settings_routes
from app.services.firebase_service import FirebaseServiceError
from app.services.gemini_service import GeminiServiceError

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    logger.info(
        "MediSense AI FastAPI backend starting.",
        extra={
            "structured": {
                "environment": settings.environment,
                "gemini_configured": bool(settings.gemini_api_key.strip()),
                "firebase_project_set": bool(settings.firebase_project_id.strip()),
                "allow_guest_ai": settings.allow_guest_ai,
                "max_upload_size_mb": settings.max_upload_size_mb,
            }
        },
    )
    yield
    logger.info("MediSense AI FastAPI backend shutting down.")


def create_app() -> FastAPI:
    app = FastAPI(
        title="MediSense AI Backend",
        description="Python FastAPI backend for medical report analysis, bilingual translation, grounded chat, and owner-scoped Firestore persistence.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def security_headers_and_request_logging(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Request-ID"] = request_id

        # Log metadata only — never log request/response bodies, prompts, tokens, or report text
        logger.info(
            "HTTP request completed.",
            extra={
                "structured": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                }
            },
        )
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Request could not be completed."
        return JSONResponse(status_code=exc.status_code, content={"error": message})

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        first_error = exc.errors()[0] if exc.errors() else {}
        msg = first_error.get("msg", "Invalid request payload.")
        if msg.startswith("Value error, "):
            msg = msg.removeprefix("Value error, ")
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": msg},
        )

    @app.exception_handler(GeminiServiceError)
    async def gemini_error_handler(_request: Request, exc: GeminiServiceError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.message})

    @app.exception_handler(FirebaseServiceError)
    async def firebase_error_handler(_request: Request, exc: FirebaseServiceError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.message})

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "Unhandled server exception.",
            extra={"structured": {"error_type": type(exc).__name__}},
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "An unexpected server error occurred. Please try again."},
        )

    app.include_router(health.router)
    app.include_router(reports.router)
    app.include_router(settings_routes.router)

    return app


app = create_app()
