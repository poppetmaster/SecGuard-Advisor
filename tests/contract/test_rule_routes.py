"""Rule routes: create draft, activate, deactivate and validation."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.fixtures.notifications import make_eligible_contact

from secguard_advisor.db.models import (
    NotificationEvent,
    NotificationRule,
    NotificationRuleEvaluation,
)
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.web.app import create_app


def _client(report_context) -> TestClient:
    return TestClient(create_app(report_context.settings, ollama_probe=lambda: False))


def _post(client: TestClient, url: str, data: dict):
    return client.post(
        url, data=data, headers={"Origin": "http://testserver"}, follow_redirects=False
    )


def test_rule_routes_lifecycle(report_context) -> None:
    contact, _ = make_eligible_contact(report_context, chat_id="123456789")
    with _client(report_context) as client:
        url = f"/cases/{report_context.case_id}/notification-rules"
        page = client.get(url)
        assert page.status_code == 200
        assert "Reglas automáticas" in page.text
        assert "Nueva versión de regla" in page.text
        assert "123456789" not in page.text
        assert "••••" in page.text

        created = _post(
            client,
            url,
            {
                "contact_ids": [contact.id],
                "synthesis_policy": "factual_only",
                "detail_level": "executive",
                "include_aliases": "on",
                "author_declared": "Responsable",
                "severity_level": "4",
            },
        )
        assert created.status_code == 303
        assert "created=" in created.headers["location"]
        page = client.get(url)
        assert "Borrador (desactivada)" in page.text
        assert "Versión 1" in page.text

        with client.app.state.session_factory() as session:
            rule = session.scalar(select(NotificationRule))
            rule_id = rule.id
            assert rule.status == "draft"
            assert session.scalar(select(NotificationEvent)) is None

        activated = _post(
            client,
            f"{url}/{rule_id}/activate",
            {"author_declared": "Responsable"},
        )
        assert activated.status_code == 200
        assert "Regla activada" in activated.text
        assert "Activa" in activated.text
        with client.app.state.session_factory() as session:
            assert session.get(NotificationRule, rule_id).status == "active"

        deactivated = _post(client, f"{url}/{rule_id}/deactivate", {})
        assert deactivated.status_code == 200
        assert "Regla desactivada" in deactivated.text
        with client.app.state.session_factory() as session:
            rule = session.get(NotificationRule, rule_id)
            assert rule.status == "disabled"
            assert rule.deactivated_at is not None


def test_rule_route_rejects_non_eligible_recipient(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    with report_context.session_factory() as session:
        from secguard_advisor.notifications.contacts import set_consent

        set_consent(session, contact.id, "revoked", declared_by="Prueba")
        session.commit()
    with _client(report_context) as client:
        response = _post(
            client,
            f"/cases/{report_context.case_id}/notification-rules",
            {"contact_ids": [contact.id], "author_declared": "Responsable"},
        )
        assert response.status_code == 422
        assert "consentimiento" in response.text.lower()


def test_rule_route_requires_recipients(report_context) -> None:
    make_eligible_contact(report_context)
    with _client(report_context) as client:
        response = _post(
            client,
            f"/cases/{report_context.case_id}/notification-rules",
            {"author_declared": "Responsable"},
        )
        assert response.status_code == 422
        assert "destinatario" in response.text.lower()


def test_rule_route_activation_requires_author(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    with _client(report_context) as client:
        url = f"/cases/{report_context.case_id}/notification-rules"
        created = _post(client, url, {"contact_ids": [contact.id], "author_declared": ""})
        assert created.status_code == 303
        with client.app.state.session_factory() as session:
            rule_id = session.scalar(select(NotificationRule)).id
        response = _post(client, f"{url}/{rule_id}/activate", {"author_declared": ""})
        assert response.status_code == 422
        assert "responsable" in response.text.lower()


def test_rule_page_does_not_send_or_evaluate(report_context) -> None:
    make_eligible_contact(report_context)
    with _client(report_context) as client:
        for _ in range(2):
            assert (
                client.get(f"/cases/{report_context.case_id}/notification-rules").status_code == 200
            )
        with client.app.state.session_factory() as session:
            assert session.scalar(select(NotificationRuleEvaluation)) is None
            assert session.scalar(select(NotificationEvent)) is None


def test_rule_route_unknown_case_is_not_found(report_context) -> None:
    with _client(report_context) as client:
        assert client.get("/cases/inexistente/notification-rules").status_code == 404


def _second_case(client) -> str:
    from secguard_advisor.db.models import Case

    with client.app.state.session_factory() as session:
        case = Case(title="Caso secundario", synthetic_notice="Escenario educativo sintético")
        session.add(case)
        session.commit()
        return case.id


def _active_rule_for(client, case_id: str, contact_id: str) -> str:
    from secguard_advisor.notifications.rules import activate_rule, create_rule

    with client.app.state.session_factory() as session:
        rule = create_rule(
            session,
            case_id=case_id,
            contact_ids=[contact_id],
            filters={"qid": "999999999"},
            content_policy={"detail_level": "executive"},
            synthesis_policy="factual_only",
            author="Responsable",
        )
        session.commit()
        rule_id = rule.id
    with client.app.state.session_factory() as session:
        activate_rule(session, case_id=case_id, rule_id=rule_id, author="Responsable")
        session.commit()
    return rule_id


def test_process_action_is_scoped_and_reports_no_matching_records(report_context) -> None:
    from tests.fixtures.notifications import FIXTURES, make_rule, stage_and_confirm

    from secguard_advisor.notifications.contacts import authorize_case
    from secguard_advisor.vulnerabilities.service import QualysImportService

    contact_a, _ = make_eligible_contact(report_context, alias="Operaciones", chat_id="111111111")
    transport = StubTelegramTransport()
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        client.app.state.telegram_transport = transport
        case_b = _second_case(client)
        contact_b, _ = make_eligible_contact(report_context, alias="Dirección", chat_id="222222222")

        with client.app.state.session_factory() as session:
            authorize_case(session, contact_id=contact_b.id, case_id=case_b, authorized=True)
            session.commit()
        _active_rule_for(client, case_b, contact_b.id)
        service = QualysImportService(client.app.state.session_factory, report_context.settings)
        staged = service.stage_import(
            case_b,
            "qualys_synthetic_valid.csv",
            (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
            manifest_path=FIXTURES / "qualys_synthetic_manifest.json",
        )
        service.confirm_import(case_b, staged.import_record.id)

        # Case A: a rule whose filters never match.
        make_rule(report_context, [contact_a.id], filters={"qid": "999999999"}, activate=True)
        stage_and_confirm(report_context)

        response = _post(
            client,
            f"/cases/{report_context.case_id}/notification-rules/process",
            {},
        )
        assert response.status_code == 200
        assert "Procesadas: 1" in response.text
        assert "Sin registros que cumplan las condiciones" in response.text
        assert transport.calls == []

        with client.app.state.session_factory() as session:
            from secguard_advisor.db.models import NotificationRuleEvaluation

            rows = list(session.scalars(select(NotificationRuleEvaluation)))
            by_case = {row.case_id: row for row in rows}
            assert by_case[report_context.case_id].status == "skipped"
            assert by_case[report_context.case_id].reason_code == "no_matching_records"
            assert by_case[case_b].status == "pending"

        # A GET never processes anything.
        client.get(f"/cases/{case_b}/notification-rules")
        with client.app.state.session_factory() as session:
            from secguard_advisor.db.models import NotificationRuleEvaluation

            rows = {row.case_id: row for row in session.scalars(select(NotificationRuleEvaluation))}
            assert rows[case_b].status == "pending"
        assert transport.calls == []


def test_evaluation_notes_distinguish_states(report_context) -> None:
    from datetime import UTC, datetime, timedelta

    from tests.fixtures.notifications import make_rule, stage_and_confirm

    from secguard_advisor.db.models import NotificationRuleEvaluation

    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        with client.app.state.session_factory() as session:
            evaluation = session.scalar(select(NotificationRuleEvaluation))
            evaluation.status = "claimed"
            evaluation.claimed_at = datetime.now(UTC).isoformat()
            session.commit()
        page = client.get(f"/cases/{report_context.case_id}/notification-rules")
        assert "Ejecución vigente" in page.text

        with client.app.state.session_factory() as session:
            evaluation = session.scalar(select(NotificationRuleEvaluation))
            evaluation.claimed_at = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
            session.commit()
        page = client.get(f"/cases/{report_context.case_id}/notification-rules")
        assert "Reclamación vencida; procesá pendientes" in page.text

        with client.app.state.session_factory() as session:
            evaluation = session.scalar(select(NotificationRuleEvaluation))
            evaluation.status = "failed"
            evaluation.error_code = "recovery_exhausted"
            session.commit()
        page = client.get(f"/cases/{report_context.case_id}/notification-rules")
        assert "Recuperación agotada; requiere revisión" in page.text

        with client.app.state.session_factory() as session:
            evaluation = session.scalar(select(NotificationRuleEvaluation))
            evaluation.status = "done"
            evaluation.error_code = None
            evaluation.reason_code = "delivery_uncertain"
            session.commit()
        page = client.get(f"/cases/{report_context.case_id}/notification-rules")
        assert "Entrega incierta; requiere revisión" in page.text
