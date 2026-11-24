"""Fábrica de la aplicación FastAPI."""

from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import text

from secguard_advisor.config import Settings, get_settings
from secguard_advisor.conversation.concurrency import GenerationSlot
from secguard_advisor.conversation.memory import open_memory
from secguard_advisor.conversation.providers.context import build_prompt_counter
from secguard_advisor.db.engine import create_engine_for_settings, create_session_factory
from secguard_advisor.db.recovery import reconcile_startup
from secguard_advisor.documents.embedding import OllamaEmbeddingClient
from secguard_advisor.evidence.budget import reconcile_startup as reconcile_budget_startup
from secguard_advisor.notifications.evaluations import recover_stale_claims
from secguard_advisor.notifications.executor import recover_interrupted
from secguard_advisor.retrieval.errors import IndexError as IndexFailure
from secguard_advisor.retrieval.index import QdrantIndex
from secguard_advisor.retrieval.instance import InstanceLockBusy, lock_conflict_code
from secguard_advisor.web.errors import AppError, error_response, message_for
from secguard_advisor.web.routes import (
    ai_settings,
    ai_usage,
    cases,
    chat,
    contacts,
    documents,
    notification_rules,
    notifications,
    reports,
    review,
    runs,
    vulnerabilities,
)

_WEB_DIR = Path(__file__).parent
_ALLOWED_HOSTS = {"127.0.0.1", "localhost", "testserver"}


def _default_ollama_probe(settings: Settings) -> bool:
    try:
        response = httpx.get(f"{settings.ollama_base_url}/api/tags", timeout=1.0)
    except httpx.HTTPError:
        return False
    return response.status_code == 200


def _origin_is_allowed(request: Request) -> bool:
    source = request.headers.get("origin") or request.headers.get("referer")
    if not source:
        return False
    host = urlsplit(source).hostname
    return host in _ALLOWED_HOSTS


def _default_qdrant_probe(settings: Settings) -> Callable[[], bool]:
    def probe() -> bool:
        index = None
        try:
            index = QdrantIndex(
                url=settings.qdrant_url,
                instance_id=settings.instance_id,
                timeout=min(settings.qdrant_timeout_seconds, 1.5),
                storage_dir=settings.storage_dir,
            )
            return index.ping()
        except Exception:
            return False
        finally:
            if index is not None:
                index.close()

    return probe


def create_app(
    settings: Settings | None = None,
    ollama_probe: Callable[[], bool] | None = None,
    qdrant_probe: Callable[[], bool] | None = None,
    embedder_factory: Callable[[], object] | None = None,
    index_factory: Callable[[], object] | None = None,
    llm_factory: Callable[[], object] | None = None,
    generation_slot: GenerationSlot | None = None,
    token_counter=None,
) -> FastAPI:
    """Construye la aplicación con sus dependencias."""
    resolved = settings or get_settings()
    probe = ollama_probe or (lambda: _default_ollama_probe(resolved))

    def default_embedder():
        return OllamaEmbeddingClient(
            base_url=resolved.ollama_base_url,
            model=resolved.ollama_embedding_model,
            dimension=resolved.embedding_dim,
            context_tokens=resolved.embedding_context_tokens,
        )

    def default_index():
        return QdrantIndex(
            url=resolved.qdrant_url,
            instance_id=resolved.instance_id,
            timeout=resolved.qdrant_timeout_seconds,
            storage_dir=resolved.storage_dir,
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        resolved.ensure_directories()
        engine = create_engine_for_settings(resolved)
        factory = create_session_factory(engine)
        app.state.settings = resolved
        app.state.engine = engine
        app.state.session_factory = factory
        memory = open_memory(resolved.checkpoints_path)
        app.state.memory = memory
        try:
            with factory() as session:
                reconcile_startup(session)
                reconcile_budget_startup(session)
                session.commit()
            recover_interrupted(factory)
            recover_stale_claims(factory)
            if not hasattr(app.state, "telegram_transport"):
                app.state.telegram_transport = None
            yield
        finally:
            memory.close()
            engine.dispose()

    app = FastAPI(
        title="SecGuard Advisor",
        version=resolved.app_version,
        lifespan=lifespan,
    )
    app.state.ollama_probe = probe
    app.state.qdrant_probe = qdrant_probe or _default_qdrant_probe(resolved)
    app.state.embedder_factory = embedder_factory or default_embedder
    app.state.index_factory = index_factory or default_index
    app.state.llm_factory = llm_factory
    app.state.llm_factory_override = llm_factory
    app.state.llm_owned_by_turn = llm_factory is None
    app.state.embedder_owned_by_turn = embedder_factory is None
    app.state.index_owned_by_turn = index_factory is None
    app.state.generation_slot = generation_slot or GenerationSlot(
        resolved.generation_queue_timeout_seconds
    )
    app.state.token_counter = token_counter or build_prompt_counter(resolved)
    app.state.token_counter_override = token_counter
    app.state.token_counter_owned_by_turn = token_counter is None
    app.state.templates = Jinja2Templates(directory=str(_WEB_DIR / "templates"))
    app.mount("/static", StaticFiles(directory=str(_WEB_DIR / "static")), name="static")
    app.include_router(ai_settings.router)
    app.include_router(ai_usage.router)
    app.include_router(cases.router)
    app.include_router(documents.router)
    app.include_router(vulnerabilities.router)
    app.include_router(reports.router)
    app.include_router(contacts.router)
    app.include_router(notifications.router)
    app.include_router(notification_rules.router)
    app.include_router(chat.router)
    app.include_router(runs.router)
    app.include_router(review.router)

    @app.get("/")
    def root():
        return RedirectResponse(url="/cases", status_code=303)

    @app.middleware("http")
    async def origin_guard(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not _origin_is_allowed(request):
            return error_response("forbidden_origin")
        return await call_next(request)

    @app.get("/healthz")
    def healthz(request: Request):
        database_ok = True
        try:
            with request.app.state.session_factory() as session:
                session.execute(text("SELECT 1"))
        except Exception:
            database_ok = False

        ollama_ok = bool(request.app.state.ollama_probe())
        if request.app.state.settings.instance_id is None:
            qdrant_state = "not_configured"
        else:
            qdrant_state = "ok" if request.app.state.qdrant_probe() else "unavailable"
        payload = {
            "status": "ok" if database_ok else "degraded",
            "database": "ok" if database_ok else "error",
            "ollama": "ok" if ollama_ok else "unavailable",
            "qdrant": qdrant_state,
        }
        return JSONResponse(
            status_code=200 if database_ok else 503,
            content=payload,
        )

    @app.exception_handler(InstanceLockBusy)
    async def lock_busy_handler(_request: Request, exc: InstanceLockBusy):
        code = lock_conflict_code(exc.owner)
        return error_response(code, message_for(code))

    @app.exception_handler(IndexFailure)
    async def index_error_handler(_request: Request, exc: IndexFailure):
        return error_response(exc.code, str(exc))

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError):
        return error_response(exc.code, exc.message)

    @app.exception_handler(404)
    async def not_found_handler(_request: Request, _exc):
        return error_response("not_found")

    @app.exception_handler(Exception)
    async def internal_error_handler(_request: Request, _exc):
        return error_response("internal_error")

    return app
