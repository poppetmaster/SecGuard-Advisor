"""Idempotent preparation of the 007 demo instance."""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from secguard_advisor.ai_config.service import auto_output_tokens, save_configuration
from secguard_advisor.config import Settings
from secguard_advisor.corpus.ingest import IngestionOutcome, ingest_public_corpus_locked
from secguard_advisor.db.models import Case, ContactChannel, Document, DocumentChunk, utc_now_iso
from secguard_advisor.documents.service import ingest_document
from secguard_advisor.documents.validation import validate_bytes
from secguard_advisor.notifications.contacts import (
    authorize_case,
    chat_fingerprint,
    create_contact,
    set_active,
    set_consent,
)
from secguard_advisor.seed.demo import seed_demo

DEMO_007_FEATURE = "007"
DEMO_007_INSTANCE_ID = "demo007"
DEMO_007_CASE_TITLE = "Operaciones de ciberseguridad (demostración)"
DEMO_007_CONTACT_CHAT_ID = "700000001"
DEMO_007_CONTACT_ALIAS = "Operaciones (demo)"
DEMO_007_MARKER = "instance.json"
DEMO_007_DOCUMENTS = (
    "politica-acceso-remoto-demo.md",
    "procedimiento-gestion-vulnerabilidades-demo.md",
)
_INSTANCE_PATTERN = re.compile(r"^demo007(-[a-z0-9]+)*$")
_MAX_DOCUMENT_BYTES = 10_000_000


class DemoRootError(RuntimeError):
    """La raíz o el marcador no autorizan la preparación."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class DemoRoot:
    root: Path
    instance_id: str
    state: str
    marker: Path
    marked: bool


@dataclass(frozen=True, slots=True)
class DemoReport:
    case_id: str
    contact_id: str
    documents: int
    chunks: int
    corpus: tuple[IngestionOutcome, ...]


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def validate_root(settings: Settings, *, repo_root: Path | None = None) -> DemoRoot:
    """Validate root and identity without creating or writing anything."""
    instance_id = (settings.instance_id or "").strip()
    if not _INSTANCE_PATTERN.fullmatch(instance_id):
        raise DemoRootError(
            "instance_not_authorized",
            "SECGUARD_INSTANCE_ID debe ser demo007 o demo007-<sufijo>.",
        )
    root = settings.storage_dir.resolve()
    repo = (repo_root or _repo_root()).resolve()
    storage_root = (repo / "storage").resolve()
    if root == storage_root or root.is_relative_to(storage_root):
        raise DemoRootError(
            "root_not_allowed",
            "La demo 007 no puede usar storage/ ni sus descendientes.",
        )
    marker = root / DEMO_007_MARKER
    marked = marker.is_file()
    if marked:
        try:
            payload = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise DemoRootError("marker_invalid", "El marcador no es JSON válido.") from exc
        if payload.get("feature") != DEMO_007_FEATURE:
            raise DemoRootError("marker_invalid", "El marcador no pertenece a 007.")
        if payload.get("instance_id") != instance_id:
            raise DemoRootError(
                "marker_mismatch",
                "El marcador pertenece a otra instancia.",
            )
    elif root.exists() and any(root.iterdir()):
        raise DemoRootError(
            "root_not_marked",
            "La raíz no está vacía y no tiene un marcador 007 válido.",
        )
    return DemoRoot(
        root=root,
        instance_id=instance_id,
        state="existing" if marked else "new",
        marker=marker,
        marked=marked,
    )


def _write_marker(path: Path, instance_id: str, *, revision: str = "pending") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "feature": DEMO_007_FEATURE,
                "instance_id": instance_id,
                "created_at": utc_now_iso(),
                "schema_revision": revision,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def init_marker(settings: Settings, *, repo_root: Path | None = None) -> DemoRoot:
    """Create the marker after validation; first authorized write."""
    info = validate_root(settings, repo_root=repo_root)
    if info.marked:
        return info
    _write_marker(info.marker, info.instance_id)
    return DemoRoot(
        root=info.root,
        instance_id=info.instance_id,
        state="existing",
        marker=info.marker,
        marked=True,
    )


def _ensure_general_case(session: Session) -> Case:
    case = session.scalar(select(Case).where(Case.title == DEMO_007_CASE_TITLE))
    if case is not None:
        return case
    case = Case(
        title=DEMO_007_CASE_TITLE,
        description=(
            "Caso ficticio de operaciones de ciberseguridad para la demostración 007. "
            "No contiene datos de una organización real."
        ),
        ai_application="Operaciones de ciberseguridad empresarial",
        data_processed="Documentos ficticios y un CSV Qualys ficticio.",
        restrictions="Datos públicos o ficticios; sin información privada.",
        context_is_synthetic=True,
        synthetic_notice="Escenario educativo sintético; datos ficticios de demostración.",
    )
    session.add(case)
    session.flush()
    return case


def _ensure_documents(
    factory: sessionmaker[Session],
    settings: Settings,
    case_id: str,
    embedder: Any,
    index: Any,
) -> None:
    base = _repo_root() / "docs" / "presentacion" / "insumos-demo"
    for filename in DEMO_007_DOCUMENTS:
        path = base / filename
        if not path.is_file():
            raise DemoRootError("document_missing", f"Falta el documento de demo: {filename}")
        upload = validate_bytes(filename, path.read_bytes(), _MAX_DOCUMENT_BYTES)
        ingest_document(
            factory,
            settings,
            scope_key=f"case:{case_id}",
            case_id=case_id,
            origin="case_evidence",
            source_id=None,
            title=filename.removesuffix(".md"),
            upload=upload,
            embedder=embedder,
            index=index,
            store_original_file=True,
        )


def _ensure_contact(session: Session, case_id: str) -> ContactChannel:
    contact = session.scalar(
        select(ContactChannel).where(
            ContactChannel.channel == "telegram",
            ContactChannel.chat_id == DEMO_007_CONTACT_CHAT_ID,
        )
    )
    if contact is None:
        contact = create_contact(
            session,
            alias=DEMO_007_CONTACT_ALIAS,
            chat_id=DEMO_007_CONTACT_CHAT_ID,
            chat_type="private",
        )
    contact.status = "verified"
    contact.verified_at = contact.verified_at or utc_now_iso()
    contact.verified_by = "Preparación de demostración 007"
    contact.verification_method = "demo_seed"
    contact.chat_fingerprint = chat_fingerprint("demo-bot", DEMO_007_CONTACT_CHAT_ID)
    contact.updated_at = utc_now_iso()
    set_consent(session, contact.id, "granted", declared_by="Preparación de demostración 007")
    set_active(session, contact.id, True)
    authorize_case(session, contact_id=contact.id, case_id=case_id, authorized=True)
    session.flush()
    return contact


def _persist_ai_configuration(session: Session, settings: Settings) -> None:
    model = settings.generation_model or settings.ollama_model
    timeout = settings.generation_timeout_seconds or min(90.0, settings.run_timeout_seconds)
    save_configuration(
        session,
        settings,
        provider="ollama",
        model=model,
        max_output_tokens=auto_output_tokens(settings),
        timeout_seconds=timeout,
    )


def _update_marker_revision(marker: Path, instance_id: str, database: Path) -> None:
    revision = "unknown"
    if database.is_file():
        try:
            with sqlite3.connect(database) as connection:
                row = connection.execute("SELECT version_num FROM alembic_version").fetchone()
                if row and row[0]:
                    revision = str(row[0])
        except sqlite3.DatabaseError:
            revision = "unknown"
    _write_marker(marker, instance_id, revision=revision)


def prepare_demo_007(
    factory: sessionmaker[Session],
    settings: Settings,
    embedder: Any,
    index: Any,
    *,
    repo_root: Path | None = None,
    corpus_ingester=ingest_public_corpus_locked,
) -> DemoReport:
    """Create or repair the demo data and public corpus idempotently."""
    info = validate_root(settings, repo_root=repo_root)
    if not info.marked:
        raise DemoRootError("marker_missing", "Ejecutá --init-marker antes de preparar.")
    if settings.telegram_transport != "stub":
        raise DemoRootError(
            "transport_not_stub",
            "La preparación 007 solo aprovisiona el contacto con transporte stub.",
        )
    with factory() as session:
        seed_demo(session)
        case = _ensure_general_case(session)
        session.commit()
        case_id = case.id
    _ensure_documents(factory, settings, case_id, embedder, index)
    with factory() as session:
        contact = _ensure_contact(session, case_id)
        _persist_ai_configuration(session, settings)
        session.commit()
        contact_id = contact.id
    outcomes = tuple(corpus_ingester(factory, settings, embedder=embedder, index=index))
    _update_marker_revision(
        info.marker, info.instance_id, settings.storage_dir / "secguard.sqlite3"
    )
    with factory() as session:
        from sqlalchemy import func

        documents = int(
            session.scalar(
                select(func.count()).select_from(Document).where(Document.case_id == case_id)
            )
            or 0
        )
        chunks = int(session.scalar(select(func.count()).select_from(DocumentChunk)) or 0)
    return DemoReport(
        case_id=case_id,
        contact_id=contact_id,
        documents=documents,
        chunks=chunks,
        corpus=outcomes,
    )


def status_snapshot(settings: Settings, *, repo_root: Path | None = None) -> dict[str, Any]:
    """Read-only status of the demo instance."""
    info = validate_root(settings, repo_root=repo_root)
    database = settings.storage_dir / "secguard.sqlite3"
    counts: dict[str, int] = {}
    tables = (
        "cases",
        "documents",
        "document_versions",
        "qualys_imports",
        "report_versions",
        "contact_channels",
        "notification_rules",
        "notification_events",
        "notification_rule_evaluations",
    )
    if database.is_file():
        try:
            uri = f"file:{database}?mode=ro"
            with sqlite3.connect(uri, uri=True) as connection:
                for table in tables:
                    try:
                        counts[table] = int(
                            connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                        )
                    except sqlite3.DatabaseError:
                        counts[table] = 0
        except sqlite3.DatabaseError:
            counts = dict.fromkeys(tables, 0)
    else:
        counts = dict.fromkeys(tables, 0)
    marker: dict[str, Any] | None = None
    if info.marked:
        try:
            marker = json.loads(info.marker.read_text(encoding="utf-8"))
        except OSError, ValueError:
            marker = None
    return {
        "root": str(info.root),
        "instance_id": info.instance_id,
        "state": info.state,
        "marker": marker,
        "counts": counts,
    }
