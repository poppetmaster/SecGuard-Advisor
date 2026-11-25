"""Guards for contact activation, status integrity and case authorization."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient
from tests.fixtures.notifications import code_from_stub

from secguard_advisor.db.models import ContactCaseLink, ContactChannel
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.contacts import (
    create_contact,
    eligibility_error,
    eligible_contacts,
    set_consent,
    set_contact_status,
)
from secguard_advisor.notifications.verification import confirm_verification, start_verification
from secguard_advisor.web.app import create_app

ORIGIN = {"Origin": "http://testserver"}
VERIFIED_OPTION = re.compile(r'<option value="verified"([^>]*)>')
REVOKED_OPTION = re.compile(r'<option value="revoked"([^>]*)>')


def _contact(context, *, verify: bool, consent: str | None, alias: str, chat_id: str) -> str:
    transport = StubTelegramTransport()
    with context.session_factory() as session:
        contact = create_contact(session, alias=alias, chat_id=chat_id)
        session.commit()
        contact_id = contact.id
    if verify:
        with context.session_factory() as session:
            start_verification(session, contact_id=contact_id, transport=transport)
            session.commit()
        with context.session_factory() as session:
            confirm_verification(
                session, contact_id=contact_id, code=code_from_stub(transport), verified_by="P"
            )
            session.commit()
    if consent is not None:
        with context.session_factory() as session:
            set_consent(session, contact_id, consent, declared_by="P")
            session.commit()
    return contact_id


def _row(client, contact_id: str) -> tuple:
    with client.app.state.session_factory() as session:
        c = session.get(ContactChannel, contact_id)
        assert c is not None
        return (c.status, c.active, c.verified_at, c.verified_by, c.consent_status)


def _client(context):
    return TestClient(create_app(context.settings, ollama_probe=lambda: False))


def _form(page: str, action: str) -> str:
    start = page.index(f'action="{action}"')
    return page[start : page.index("</form>", start)]


def test_rejected_status_is_rolled_back(report_context) -> None:
    # C4: demote + activate fails and must not leave the contact demoted.
    cid = _contact(report_context, verify=True, consent="granted", alias="A", chat_id="111111111")
    with _client(report_context) as client:
        before = _row(client, cid)
        response = client.post(
            f"/settings/contacts/{cid}/status",
            data={"status": "unverified", "active": "on"},
            headers=ORIGIN,
        )
        assert response.status_code == 422
        assert "No se activa un contacto sin verificar." in response.text
        assert _row(client, cid) == before
        assert before[0] == "verified"


def test_invalid_status_is_rejected(report_context) -> None:
    # C3: an unknown or wrongly cased status never persists.
    cid = _contact(report_context, verify=True, consent="granted", alias="A", chat_id="111111111")
    with _client(report_context) as client:
        before = _row(client, cid)
        for value in ("bogus", "VERIFIED"):
            response = client.post(
                f"/settings/contacts/{cid}/status", data={"status": value}, headers=ORIGIN
            )
            assert response.status_code == 422
            assert "El estado del contacto no es válido." in response.text
        assert _row(client, cid) == before


def test_selector_shows_revoked_and_keeps_verified_selectable(report_context) -> None:
    # C3: the selector reflects the persisted state, not a fixed default.
    cid = _contact(report_context, verify=True, consent=None, alias="R", chat_id="111111111")
    with report_context.session_factory() as session:
        set_contact_status(session, cid, "revoked")
        session.commit()
    with _client(report_context) as client:
        form = _form(client.get("/settings/contacts").text, f"/settings/contacts/{cid}/status")
        assert "selected" in REVOKED_OPTION.search(form).group(1)
        assert "selected" not in VERIFIED_OPTION.search(form).group(1)
        # Documented decision: a contact that already confirmed a code may return to
        # "verified"; it cannot reach that state without a recorded verification.
        assert "disabled" not in VERIFIED_OPTION.search(form).group(1)


def test_activation_and_link_drive_eligibility(report_context) -> None:
    # C1/C5 interaction: the new form flow feeds report-recipient eligibility.
    cid = _contact(report_context, verify=True, consent="granted", alias="A", chat_id="111111111")
    case_id = report_context.case_id
    with _client(report_context) as client:
        with client.app.state.session_factory() as session:
            contact = session.get(ContactChannel, cid)
            assert (
                eligibility_error(session, contact=contact, case_id=case_id) == "contact_unverified"
            )
        client.post(
            f"/settings/contacts/{cid}/status",
            data={"status": "verified", "active": "on"},
            headers=ORIGIN,
        )
        with client.app.state.session_factory() as session:
            contact = session.get(ContactChannel, cid)
            assert (
                eligibility_error(session, contact=contact, case_id=case_id)
                == "case_not_authorized"
            )
        client.post(f"/cases/{case_id}/contacts/{cid}", data={"authorized": "on"}, headers=ORIGIN)
        with client.app.state.session_factory() as session:
            assert eligible_contacts(session, case_id) == [session.get(ContactChannel, cid)]
        client.post(f"/cases/{case_id}/contacts/{cid}", data={}, headers=ORIGIN)
        with client.app.state.session_factory() as session:
            link = session.get(ContactCaseLink, (cid, case_id))
            assert link is not None and link.authorized is False
            contact = session.get(ContactChannel, cid)
            assert (
                eligibility_error(session, contact=contact, case_id=case_id)
                == "case_not_authorized"
            )
            assert eligible_contacts(session, case_id) == []
