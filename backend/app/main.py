"""NeuroRoute FastAPI application entrypoint."""

import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import anomalies, causal, dashboard, datasets, health, interventions, reliability
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging_config import configure_logging
from app.schemas.common import ErrorResponse, RootResponse

settings = get_settings()
configure_logging(debug=settings.debug)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Adaptive AI inference architecture that decides the compute path per input.",
    debug=False,  # never let Starlette render debug tracebacks; we handle errors ourselves
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix=settings.api_v1_prefix)
app.include_router(datasets.router, prefix=settings.api_v1_prefix)
app.include_router(anomalies.router, prefix=settings.api_v1_prefix)
app.include_router(causal.router, prefix=settings.api_v1_prefix)
app.include_router(interventions.router, prefix=settings.api_v1_prefix)
app.include_router(reliability.router, prefix=settings.api_v1_prefix)
app.include_router(dashboard.router, prefix=settings.api_v1_prefix)

# Browser UI, same origin. /app serves the React build (frontend-app/dist) when it exists, otherwise the
# plain HTML/JS version; the plain version is always kept at /classic as a no-build fallback.
_ROOT = Path(__file__).resolve().parents[2]
_REACT_DIR, _CLASSIC_DIR = _ROOT / "frontend-app" / "dist", _ROOT / "frontend"
_APP_DIR = _REACT_DIR if (_REACT_DIR / "index.html").is_file() else _CLASSIC_DIR
if (_APP_DIR / "index.html").is_file():
    app.mount("/app", StaticFiles(directory=_APP_DIR, html=True), name="frontend")
if _APP_DIR != _CLASSIC_DIR and (_CLASSIC_DIR / "index.html").is_file():
    app.mount("/classic", StaticFiles(directory=_CLASSIC_DIR, html=True), name="frontend-classic")


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    body = ErrorResponse(error=exc.error, message=exc.message, detail=exc.detail, issues=exc.issues)
    return JSONResponse(status_code=exc.status_code, content=body.model_dump())


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    issues = [{"location": ".".join(str(p) for p in e["loc"]), "message": e["msg"], "code": e["type"]}
              for e in exc.errors()]
    body = ErrorResponse(error="validation_error", message="The request is invalid.", issues=issues)
    return JSONResponse(status_code=422, content=body.model_dump())


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    # Only expose the error text outside production when DEBUG is on.
    detail = str(exc) if settings.debug and not settings.is_production else None
    body = ErrorResponse(
        error="internal_server_error",
        message="An unexpected error occurred.",
        detail=detail,
    )
    return JSONResponse(status_code=500, content=body.model_dump())


@app.get("/", response_model=RootResponse, tags=["root"])
def root() -> RootResponse:
    return RootResponse(
        service=settings.app_name,
        version=settings.app_version,
        status="running",
    )
