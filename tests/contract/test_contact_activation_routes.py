"""Regression tests for contact activation and case authorization forms."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.fixtures.notifications import code_from_stub

from secguard_advisor.db.models import ContactCaseLink, ContactChannel
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.contacts import (
    create_contact,
    set_consent,
)
from secguard_advisor.notifications.verification import confirm_verification, start_verification
from secguard_advisor.web.app import create_app

ORIGIN = {"Origin": "http://testserver"}
VERIFIED_OPTION = re.compile(r'<option value="verified"([^>]*)>')


def _create_contact(
    context,
    *,
    verify: bool,
    consent: str | None,
    alias: str = "Guardia",
    chat_id: str = "123456789",
) -> tuple[str, StubTelegramTransport]:
    transport = StubTelegramTransport()
    with context.session_factory() as session:
        contact = create_contact(session, alias=alias, chat_id=chat_id)
        session.commit()
        contact_id = contact.id
    if verify:
        with context.session_factory() as session:
            start_verification(session, contact_id=contact_id, transport=transport)
            session.commit()
        code = code_from_stub(transport)
        with context.session_factory() as session:
            confirm_verification(session, contact_id=contact_id, code=code, verified_by="Prueba")
            session.commit()
    if consent is not None:
        with context.session_factory() as session:
            set_consent(session, contact_id, consent, declared_by="Prueba")
            session.commit()
    return contact_id, transport


def _form(page: str, action: str) -> str:
    start = page.index(f'action="{action}"')
    return page[start : page.index("</form>", start)]


def _contact_row(client, contact_id: str) -> ContactChannel:
    with client.app.state.session_factory() as session:
        contact = session.get(ContactChannel, contact_id)
        assert contact is not None
        return contact


def _case_link(client, contact_id: str, case_id: str) -> ContactCaseLink | None:
    with client.app.state.session_factory() as session:
        return session.get(ContactCaseLink, (contact_id, case_id))


def test_verified_contact_activates_and_keeps_verification(report_context) -> None:
    transport = StubTelegramTransport()
    contact_id, _ = _create_contact(report_context, verify=True, consent="granted")
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        client.app.state.telegram_transport = transport
        before = _contact_row(client, contact_id)
        assert before.status == "verified"
        assert before.active is False

        response = client.post(
            f"/settings/contacts/{contact_id}/status",
            data={"status": "verified", "active": "on"},
            headers=ORIGIN,
        )
        assert response.status_code == 200
        assert "Estado actualizado." in response.text
        assert "No se activa un contacto sin verificar" not in response.text

        after = _contact_row(client, contact_id)
        assert after.active is True
        assert after.status == "verified"
        assert after.verified_at == before.verified_at
        assert after.verified_by == "Prueba"


def test_omitted_status_keeps_persisted_verification(report_context) -> None:
    transport = StubTelegramTransport()
    contact_id, _ = _create_contact(report_context, verify=True, consent="granted")
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        client.app.state.telegram_transport = transport
        verified_at = _contact_row(client, contact_id).verified_at
        response = client.post(
            f"/settings/contacts/{contact_id}/status",
            data={"active": "on"},
            headers=ORIGIN,
        )
        assert response.status_code == 200
        row = _contact_row(client, contact_id)
        assert row.active is True
        assert row.status == "verified"
        assert row.verified_at == verified_at


def test_activation_rejected_without_verification(report_context) -> None:
    transport = StubTelegramTransport()
    contact_id, _ = _create_contact(report_context, verify=False, consent="granted")
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        client.app.state.telegram_transport = transport
        response = client.post(
            f"/settings/contacts/{contact_id}/status",
            data={"status": "unverified", "active": "on"},
            headers=ORIGIN,
        )
        assert response.status_code == 422
        assert "No se activa un contacto sin verificar" in response.text
        row = _contact_row(client, contact_id)
        assert row.active is False
        assert row.status == "unverified"

        omitted = client.post(
            f"/settings/contacts/{contact_id}/status",
            data={"active": "on"},
            headers=ORIGIN,
        )
        assert omitted.status_code == 422
        assert _contact_row(client, contact_id).active is False


def test_activation_rejected_without_consent(report_context) -> None:
    transport = StubTelegramTransport()
    contact_id, _ = _create_contact(report_context, verify=True, consent="pending")
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        client.app.state.telegram_transport = transport
        response = client.post(
            f"/settings/contacts/{contact_id}/status",
            data={"status": "verified", "active": "on"},
            headers=ORIGIN,
        )
        assert response.status_code == 422
        assert "No se activa un contacto sin consentimiento" in response.text
        row = _contact_row(client, contact_id)
        assert row.active is False
        assert row.status == "verified"


def test_selector_cannot_forge_verification(report_context) -> None:
    transport = StubTelegramTransport()
    contact_id, _ = _create_contact(report_context, verify=False, consent="granted")
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        client.app.state.telegram_transport = transport
        response = client.post(
            f"/settings/contacts/{contact_id}/status",
            data={"status": "verified", "active": "on"},
            headers=ORIGIN,
        )
        assert response.status_code == 422
        assert "La verificación solo la registra el desafío" in response.text
        row = _contact_row(client, contact_id)
        assert row.status == "unverified"
        assert row.verified_at is None
        assert row.active is False

        page = client.get("/settings/contacts")
        form = _form(page.text, f"/settings/contacts/{contact_id}/status")
        option = VERIFIED_OPTION.search(form)
        assert option is not None
        assert "disabled" in option.group(1)
        assert "selected" not in option.group(1)


def test_verified_contact_renders_selectable_current_status(report_context) -> None:
    transport = StubTelegramTransport()
    contact_id, _ = _create_contact(report_context, verify=True, consent="granted")
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        client.app.state.telegram_transport = transport
        page = client.get("/settings/contacts")
        form = _form(page.text, f"/settings/contacts/{contact_id}/status")
        option = VERIFIED_OPTION.search(form)
        assert option is not None
        assert "disabled" not in option.group(1)
        assert "selected" in option.group(1)


def test_case_authorization_saved_and_withdrawn(report_context) -> None:
    transport = StubTelegramTransport()
    contact_id, _ = _create_contact(report_context, verify=True, consent="granted")
    link_action = f"/cases/{report_context.case_id}/contacts/{contact_id}"
    destinations = f"/cases/{report_context.case_id}/destinations"
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        client.app.state.telegram_transport = transport
        page = client.get(destinations)
        assert 'name="authorized" value="on" checked' not in page.text

        granted = client.post(link_action, data={"authorized": "on"}, headers=ORIGIN)
        assert granted.status_code == 200
        link = _case_link(client, contact_id, report_context.case_id)
        assert link is not None and link.authorized is True
        page = client.get(destinations)
        assert 'name="authorized" value="on" checked' in page.text

        withdrawn = client.post(link_action, data={}, headers=ORIGIN)
        assert withdrawn.status_code == 200
        link = _case_link(client, contact_id, report_context.case_id)
        assert link is not None and link.authorized is False
        page = client.get(destinations)
        assert 'name="authorized" value="on" checked' not in page.text


def test_authorized_links_are_rendered_per_contact(report_context) -> None:
    transport = StubTelegramTransport()
    first, _ = _create_contact(
        report_context, verify=True, consent="granted", alias="Uno", chat_id="123456789"
    )
    second, _ = _create_contact(
        report_context, verify=True, consent="granted", alias="Dos", chat_id="987654321"
    )
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        client.app.state.telegram_transport = transport
        client.post(
            f"/cases/{report_context.case_id}/contacts/{first}",
            data={"authorized": "on"},
            headers=ORIGIN,
        )
        destinations = f"/cases/{report_context.case_id}/destinations"
        first_page = client.get(f"{destinations}?q=Uno")
        second_page = client.get(f"{destinations}?q=Dos")
        assert "Uno" in first_page.text and "Dos" not in first_page.text
        assert 'name="authorized" value="on" checked' in first_page.text
        assert "Dos" in second_page.text
        assert 'name="authorized" value="on" checked' not in second_page.text
        with client.app.state.session_factory() as session:
            assert (
                session.scalar(select(ContactCaseLink).where(ContactCaseLink.contact_id == second))
                is None
            )
