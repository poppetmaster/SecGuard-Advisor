"""Integrated 007 demonstration journey with real Ollama/Qdrant and stub Telegram."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from tests.fixtures.qdrant import server_index
from tests.fixtures.real_corpus import real_embedder

from secguard_advisor.config import Settings
from secguard_advisor.db.base import Base
from secguard_advisor.db.engine import create_engine_for_url, create_session_factory
from secguard_advisor.db.models import (
    Case,
    ContactChannel,
    Document,
    DocumentChunk,
    Message,
    MessageCitation,
    NotificationEvent,
    NotificationRule,
    NotificationRuleEvaluation,
    QualysImport,
    ReportVersion,
    Run,
    RunToolCall,
)
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.seed.demo_007 import (
    DEMO_007_CASE_TITLE,
    init_marker,
    prepare_demo_007,
    status_snapshot,
)
from secguard_advisor.web.app import create_app

pytestmark = pytest.mark.integration

HEADERS = {"Origin": "http://testserver"}
FIXTURES = Path("docs/presentacion/insumos-demo")


def _settings(tmp_path: Path) -> Settings:
    suffix = uuid.uuid4().hex[:8]
    return Settings(
        _env_file=None,
        storage_dir=tmp_path / "demo-007",
        instance_id=f"demo007-{suffix}",
        generation_provider="ollama",
        generation_model="qwen3.5:9b",
        telegram_transport="stub",
    )


def _prepare(settings: Settings):
    init_marker(settings)
    engine = create_engine_for_url(settings.database_url)
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    embedder = real_embedder(settings)
    index = server_index(settings)
    try:
        report = prepare_demo_007(factory, settings, embedder, index)
    finally:
        embedder.close()
        index.close()
        engine.dispose()
    return report


def _latest_rule(factory) -> str:
    with factory() as session:
        return session.scalar(
            select(NotificationRule.id).order_by(NotificationRule.created_at.desc())
        )


def _import_csv(client: TestClient, case_id: str, filename: str) -> str:
    with (FIXTURES / filename).open("rb") as handle:
        response = client.post(
            f"/cases/{case_id}/vulnerabilities/imports/validate",
            files={"file": (filename, handle, "text/csv")},
            headers=HEADERS,
            follow_redirects=True,
        )
    assert response.status_code == 200
    with client.app.state.session_factory() as session:
        record = session.scalar(
            select(QualysImport)
            .where(QualysImport.case_id == case_id, QualysImport.status == "staged")
            .order_by(QualysImport.created_at.desc())
        )
        assert record is not None
        return record.id


def _confirm_import(client: TestClient, case_id: str, import_id: str) -> None:
    response = client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HEADERS,
        follow_redirects=False,
    )
    assert response.status_code == 303


def _ask(client: TestClient, case_id: str, question: str) -> None:
    response = client.post(
        f"/cases/{case_id}/chat/messages",
        data={"question": question},
        headers=HEADERS,
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Error interno" not in response.text


def _count(factory, model) -> int:
    with factory() as session:
        return int(session.scalar(select(func.count()).select_from(model)) or 0)


def test_007_demo_journey(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    report = _prepare(settings)
    case_id = report.case_id
    transport = StubTelegramTransport()
    app = create_app(settings, ollama_probe=lambda: True)
    app.state.telegram_transport = transport
    with TestClient(app) as client:
        factory = client.app.state.session_factory
        # 1. Case and documents
        assert client.get(f"/cases/{case_id}").status_code == 200
        documents = client.get(f"/cases/{case_id}/documents")
        assert documents.status_code == 200
        with factory() as session:
            case = session.get(Case, case_id)
            assert case is not None and case.title == DEMO_007_CASE_TITLE
            assert (
                session.scalar(
                    select(func.count()).select_from(Document).where(Document.case_id == case_id)
                )
                == 2
            )
            assert session.scalar(select(func.count()).select_from(DocumentChunk)) > 0

        # 2. Citation and follow-up with memory
        _ask(client, case_id, "¿Cada cuánto se revisan los accesos remotos?")
        _ask(client, case_id, "¿Y quién aprueba las excepciones a esa política?")
        with factory() as session:
            assert session.scalar(select(func.count()).select_from(Message)) >= 4
            assert session.scalar(select(func.count()).select_from(MessageCitation)) >= 1
            runs = list(session.scalars(select(Run).order_by(Run.started_at)))
            assert len(runs) >= 2
            assert runs[0].conversation_id == runs[1].conversation_id

        # 3. Import #1, findings_query, report and manual send
        first_import = _import_csv(client, case_id, "hallazgos-demo-ficticios.csv")
        _confirm_import(client, case_id, first_import)
        _ask(
            client,
            case_id,
            "¿Cuántas vulnerabilidades de severidad 5 hay en la instantánea confirmada?",
        )
        with factory() as session:
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(RunToolCall)
                    .where(RunToolCall.tool_name == "findings_query")
                )
                >= 1
            )
        report_response = client.post(
            f"/cases/{case_id}/reports",
            data={"snapshot_id": first_import, "author": "Demostración 007"},
            headers=HEADERS,
            follow_redirects=False,
        )
        assert report_response.status_code == 303
        version_url = report_response.headers["location"]
        assert client.get(version_url).status_code == 200
        assert client.get(version_url + "/pdf").status_code == 200
        with factory() as session:
            version = session.scalar(
                select(ReportVersion).order_by(ReportVersion.created_at.desc())
            )
            assert version is not None and version.status == "ready"
            report_id, version_number = version.report_id, version.version_number
        confirmation = client.post(
            f"/cases/{case_id}/reports/{report_id}/versions/{version_number}/confirmations",
            data={"contact_ids": [report.contact_id], "created_by": "Demostración 007"},
            headers=HEADERS,
            follow_redirects=False,
        )
        assert confirmation.status_code == 303
        confirmation_id = confirmation.headers["location"].split("confirmation_id=")[-1]
        sent = client.post(
            f"/cases/{case_id}/reports/{report_id}/versions/{version_number}/notifications",
            data={"confirmation_id": confirmation_id},
            headers=HEADERS,
            follow_redirects=False,
        )
        assert sent.status_code == 303
        assert sum(1 for call in transport.calls if call.method == "send_message") == 1

        # 4. Rule R1 + import #2 -> automatic delivery
        created_rule = client.post(
            f"/cases/{case_id}/notification-rules",
            data={
                "contact_ids": [report.contact_id],
                "qid": "900001",
                "author_declared": "Demostración 007",
                "synthesis_policy": "factual_only",
            },
            headers=HEADERS,
            follow_redirects=False,
        )
        assert created_rule.status_code == 303
        rule_r1 = _latest_rule(factory)
        activated = client.post(
            f"/cases/{case_id}/notification-rules/{rule_r1}/activate",
            data={"author_declared": "Demostración 007"},
            headers=HEADERS,
            follow_redirects=True,
        )
        assert activated.status_code == 200
        second_import = _import_csv(client, case_id, "hallazgos-demo-ficticios-coincidente.csv")
        _confirm_import(client, case_id, second_import)
        with factory() as session:
            automatic = session.scalar(
                select(NotificationEvent).where(NotificationEvent.mode == "automatic")
            )
            assert automatic is not None and automatic.status == "accepted"
            assert automatic.rule_id == rule_r1
        assert sum(1 for call in transport.calls if call.method == "send_document") == 2

        # 5. Rule R2 + import #3 -> no matching records, no delivery
        created_rule = client.post(
            f"/cases/{case_id}/notification-rules",
            data={
                "contact_ids": [report.contact_id],
                "qid": "999999999",
                "author_declared": "Demostración 007",
                "synthesis_policy": "factual_only",
            },
            headers=HEADERS,
            follow_redirects=False,
        )
        assert created_rule.status_code == 303
        rule_r2 = _latest_rule(factory)
        client.post(
            f"/cases/{case_id}/notification-rules/{rule_r2}/activate",
            data={"author_declared": "Demostración 007"},
            headers=HEADERS,
            follow_redirects=True,
        )
        third_import = _import_csv(client, case_id, "hallazgos-demo-ficticios-sin-coincidencia.csv")
        _confirm_import(client, case_id, third_import)
        with factory() as session:
            skipped = session.scalar(
                select(NotificationRuleEvaluation).where(
                    NotificationRuleEvaluation.rule_id == rule_r2
                )
            )
            assert skipped is not None
            assert skipped.status == "skipped"
            assert skipped.reason_code == "no_matching_records"
            assert session.scalar(select(func.count()).select_from(NotificationEvent)) == 2
        assert sum(1 for call in transport.calls if call.method == "send_document") == 2

        # 6. History, pending processing and no duplicates
        history = client.get(f"/cases/{case_id}/notifications")
        assert history.status_code == 200
        assert "Automático" in history.text
        processed = client.post(
            f"/cases/{case_id}/notification-rules/process", headers=HEADERS, follow_redirects=True
        )
        assert processed.status_code == 200
        assert "No había evaluaciones pendientes" in processed.text

        # 7. Persistence after reopening the same instance
        before = {
            "cases": _count(factory, Case),
            "documents": _count(factory, Document),
            "messages": _count(factory, Message),
            "imports": _count(factory, QualysImport),
            "versions": _count(factory, ReportVersion),
            "contacts": _count(factory, ContactChannel),
            "rules": _count(factory, NotificationRule),
            "events": _count(factory, NotificationEvent),
            "evaluations": _count(factory, NotificationRuleEvaluation),
        }
        snapshot = status_snapshot(settings)
        assert snapshot["counts"]["cases"] == before["cases"]
        assert snapshot["counts"]["documents"] == before["documents"]

    restarted = create_app(settings, ollama_probe=lambda: True)
    restarted.state.telegram_transport = StubTelegramTransport()
    with TestClient(restarted) as client:
        factory = client.app.state.session_factory
        after = {
            "cases": _count(factory, Case),
            "documents": _count(factory, Document),
            "messages": _count(factory, Message),
            "imports": _count(factory, QualysImport),
            "versions": _count(factory, ReportVersion),
            "contacts": _count(factory, ContactChannel),
            "rules": _count(factory, NotificationRule),
            "events": _count(factory, NotificationEvent),
            "evaluations": _count(factory, NotificationRuleEvaluation),
        }
        assert after == before
        assert client.get(f"/cases/{case_id}/notifications").status_code == 200
