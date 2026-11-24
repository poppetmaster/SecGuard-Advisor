"""Integrated A → B → C journey with a rule and a stub transport."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.fixtures.notifications import FIXTURES, make_eligible_contact

from secguard_advisor.db.models import (
    NotificationEvent,
    NotificationRuleEvaluation,
    ReportVersion,
)
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.vulnerabilities.service import QualysImportService
from secguard_advisor.web.app import create_app

pytestmark = pytest.mark.integration


def _stage(report_context) -> str:
    service = QualysImportService(report_context.session_factory, report_context.settings)
    result = service.stage_import(
        report_context.case_id,
        "qualys_synthetic_valid.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
        manifest_path=FIXTURES / "qualys_synthetic_manifest.json",
    )
    return result.import_record.id


def _post(client: TestClient, url: str, data: dict | None = None):
    return client.post(
        url,
        data=data or {},
        headers={"Origin": "http://testserver"},
        follow_redirects=False,
    )


def test_report_notifications_journey(report_context) -> None:
    contact, _ = make_eligible_contact(report_context, alias="Operaciones", chat_id="123456789")
    import_id = _stage(report_context)
    transport = StubTelegramTransport()
    app = create_app(report_context.settings, ollama_probe=lambda: False)
    app.state.telegram_transport = transport
    with TestClient(app) as client:
        rules_url = f"/cases/{report_context.case_id}/notification-rules"
        created = _post(
            client,
            rules_url,
            {
                "contact_ids": [contact.id],
                "synthesis_policy": "factual_only",
                "detail_level": "executive",
                "include_aliases": "on",
                "author_declared": "Responsable",
            },
        )
        assert created.status_code == 303
        with client.app.state.session_factory() as session:
            from secguard_advisor.db.models import NotificationRule

            rule_id = session.scalar(select(NotificationRule.id))
        activated = _post(
            client, f"{rules_url}/{rule_id}/activate", {"author_declared": "Responsable"}
        )
        assert activated.status_code == 200
        assert "Activa" in activated.text

        confirmed = _post(
            client,
            f"/cases/{report_context.case_id}/vulnerabilities/imports/{import_id}/confirm",
        )
        assert confirmed.status_code == 303

        with client.app.state.session_factory() as session:
            evaluation = session.scalar(select(NotificationRuleEvaluation))
            assert evaluation is not None
            assert evaluation.status == "done"
            assert evaluation.report_version_id is not None
            version = session.get(ReportVersion, evaluation.report_version_id)
            assert version.status == "ready"
            assert version.synthesis_status == "not_requested"
            event = session.scalar(select(NotificationEvent))
            assert event.mode == "automatic"
            assert event.status == "accepted"
            assert event.rule_id == rule_id
            version_id = version.id

        assert sum(1 for call in transport.calls if call.method == "send_message") == 1
        assert sum(1 for call in transport.calls if call.method == "send_document") == 1

        history = client.get(f"/cases/{report_context.case_id}/notifications")
        assert history.status_code == 200
        assert "Aceptado por Telegram" in history.text
        assert "Automático" in history.text
        assert "123456789" not in history.text

        report_page = client.get(f"/cases/{report_context.case_id}/reports")
        assert report_page.status_code == 200
        assert "v1" in report_page.text or "Versión 1" in report_page.text

        # The manual path still works and does not duplicate the automatic delivery.
        version_number = version.version_number
        report_id = version.report_id
        manual_url = (
            f"/cases/{report_context.case_id}/reports/{report_id}/versions/"
            f"{version_number}/confirmations"
        )
        manual = _post(client, manual_url, {"contact_ids": [contact.id], "created_by": "Persona"})
        assert manual.status_code == 303
        confirmation_id = manual.headers["location"].split("confirmation_id=")[-1]
        sent = _post(
            client,
            f"/cases/{report_context.case_id}/reports/{report_id}/versions/"
            f"{version_number}/notifications",
            {"confirmation_id": confirmation_id},
        )
        assert sent.status_code == 303
        assert len(transport.calls) == 2
        with client.app.state.session_factory() as session:
            assert session.query(NotificationEvent).count() == 1
            assert session.query(ReportVersion).count() == 1
            assert session.scalar(select(ReportVersion.id)) == version_id

    # Restart: the same confirmation must not duplicate evaluations or events.
    restarted = StubTelegramTransport()
    app2 = create_app(report_context.settings, ollama_probe=lambda: False)
    app2.state.telegram_transport = restarted
    with TestClient(app2) as client:
        again = _post(
            client,
            f"/cases/{report_context.case_id}/vulnerabilities/imports/{import_id}/confirm",
        )
        assert again.status_code == 303
        with client.app.state.session_factory() as session:
            assert session.query(NotificationEvent).count() == 1
            assert session.query(ReportVersion).count() == 1
    assert restarted.calls == []
