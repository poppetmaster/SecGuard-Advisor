"""Unit tests for the 007 demo instance preparation and guards."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import func, select

from secguard_advisor.ai_config.service import load_view
from secguard_advisor.config import Settings
from secguard_advisor.db.base import Base
from secguard_advisor.db.engine import create_engine_for_url, create_session_factory
from secguard_advisor.db.models import (
    Case,
    ContactChannel,
    Document,
    DocumentChunk,
)
from secguard_advisor.documents.embedding import EmbeddingResult
from secguard_advisor.seed.demo_007 import (
    DEMO_007_CASE_TITLE,
    DemoRootError,
    init_marker,
    prepare_demo_007,
    status_snapshot,
    validate_root,
)

REPO = Path(__file__).resolve().parents[2]


class FakeEmbedder:
    model = "demo-embedding"
    dimension = 3

    def embed_one(self, text: str, *, kind: str = "document", title: str | None = None):
        return EmbeddingResult(
            vector=[0.1, 0.2, 0.3],
            token_count=1,
            model=self.model,
            dimension=self.dimension,
            prompt=text,
        )

    def close(self) -> None:
        return None


class FakeIndex:
    def upsert(self, scope, model: str, dimension: int, chunks) -> None:
        return None

    def delete_version(self, scope, model: str, dimension: int, version_id: str) -> None:
        return None


def _settings(root: Path, **overrides) -> Settings:
    values = {
        "storage_dir": root,
        "instance_id": "demo007-test",
        "generation_provider": "ollama",
        "generation_model": "qwen3.5:9b",
        "telegram_transport": "stub",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def _factory(root: Path):
    settings = _settings(root)
    engine = create_engine_for_url(settings.database_url)
    Base.metadata.create_all(engine)
    return engine, create_session_factory(engine), settings


def _prepare(root: Path):
    settings = _settings(root)
    info = init_marker(settings)
    engine, factory, settings = _factory(root)
    embedder = FakeEmbedder()
    index = FakeIndex()
    report = prepare_demo_007(
        factory,
        settings,
        embedder,
        index,
        corpus_ingester=lambda *_args, **_kwargs: [],
    )
    engine.dispose()
    return settings, info, report


def test_validate_is_read_only_and_init_marker_is_first_write(tmp_path: Path) -> None:
    root = tmp_path / "demo-007"
    settings = _settings(root)
    info = validate_root(settings)
    assert info.state == "new"
    assert not root.exists()
    with pytest.raises(DemoRootError) as error:
        init_marker(_settings(root, instance_id="otra-instancia"))
    assert error.value.code == "instance_not_authorized"
    assert not root.exists()
    created = init_marker(settings)
    assert created.marked
    payload = json.loads((root / "instance.json").read_text(encoding="utf-8"))
    assert payload["feature"] == "007"
    assert payload["instance_id"] == "demo007-test"


def test_prepare_is_idempotent_and_creates_general_case(tmp_path: Path) -> None:
    root = tmp_path / "demo-007"
    settings, _info, first = _prepare(root)
    _settings2, _info2, second = _prepare(root)
    assert first.case_id == second.case_id
    assert first.contact_id == second.contact_id
    assert first.documents == 2
    assert second.documents == 2
    engine, factory, _ = _factory(root)
    try:
        with factory() as session:
            case = session.scalar(select(Case).where(Case.title == DEMO_007_CASE_TITLE))
            assert case is not None
            assert session.scalar(select(func.count()).select_from(Case)) == 2
            assert (
                session.scalar(
                    select(func.count()).select_from(Document).where(Document.case_id == case.id)
                )
                == 2
            )
            assert session.scalar(select(func.count()).select_from(DocumentChunk)) > 0
            contact = session.scalar(select(ContactChannel))
            assert contact.status == "verified"
            assert contact.consent_status == "granted"
            assert contact.active is True
            view = load_view(session, settings)
            assert view.active_profile.provider == "ollama"
            assert view.active_profile.model == "qwen3.5:9b"
    finally:
        engine.dispose()


def test_guard_rejects_storage_and_unmarked_roots(tmp_path: Path) -> None:
    with pytest.raises(DemoRootError) as error:
        validate_root(_settings(REPO / "storage" / "demo"))
    assert error.value.code == "root_not_allowed"
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    (foreign / "other.sqlite3").write_bytes(b"x")
    with pytest.raises(DemoRootError) as error:
        validate_root(_settings(foreign))
    assert error.value.code == "root_not_marked"
    marked = tmp_path / "marked"
    marked.mkdir()
    (marked / "instance.json").write_text(
        json.dumps({"feature": "007", "instance_id": "otra"}), encoding="utf-8"
    )
    with pytest.raises(DemoRootError) as error:
        validate_root(_settings(marked))
    assert error.value.code == "marker_mismatch"


def test_prepare_requires_stub_transport(tmp_path: Path) -> None:
    root = tmp_path / "demo-007"
    settings = _settings(root, telegram_transport="real")
    init_marker(settings)
    engine, factory, _ = _factory(root)
    try:
        with pytest.raises(DemoRootError) as error:
            prepare_demo_007(
                factory,
                settings,
                FakeEmbedder(),
                FakeIndex(),
                corpus_ingester=lambda *_args, **_kwargs: [],
            )
        assert error.value.code == "transport_not_stub"
    finally:
        engine.dispose()


def test_persistence_after_reopen(tmp_path: Path) -> None:
    root = tmp_path / "demo-007"
    _settings, _info, report = _prepare(root)
    engine, factory, settings = _factory(root)
    try:
        with factory() as session:
            assert session.scalar(select(func.count()).select_from(Case)) == 2
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(Document)
                    .where(Document.case_id == report.case_id)
                )
                == 2
            )
            assert session.scalar(select(func.count()).select_from(ContactChannel)) == 1
            snapshot = status_snapshot(settings)
            assert snapshot["counts"]["cases"] == 2
            assert snapshot["counts"]["documents"] == 2
    finally:
        engine.dispose()
