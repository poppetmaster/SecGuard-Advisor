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
