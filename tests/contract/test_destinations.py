"""Destinations page: server-side search, authorization and eligibility reasons."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient
from sqlalchemy import event, select
from tests.fixtures.notifications import code_from_stub

from secguard_advisor.db.models import Case, ContactCaseLink, ContactChannel
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.contacts import (
    authorize_case,
    create_contact,
    eligibility_error,
    eligible_contacts,
    get_contact,
    set_active,
    set_consent,
)
from secguard_advisor.notifications.verification import confirm_verification, start_verification
from secguard_advisor.web.app import create_app

ORIGIN = {"Origin": "http://testserver"}
CHECKBOX = re.compile(r'<input[^>]*name="authorized"[^>]*>')


def _client(context) -> TestClient:
    return TestClient(create_app(context.settings, ollama_probe=lambda: False))


def _contact(
    context,
    *,
    alias: str,
    chat_id: str,
    verify: bool = False,
    consent: str | None = None,
    active: bool = False,
) -> str:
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
                session, contact_id=contact_id, code=code_from_stub(transport), verified_by="Prueba"
            )
            session.commit()
    if consent is not None:
        with context.session_factory() as session:
            set_consent(session, contact_id, consent, declared_by="Prueba")
            session.commit()
    if active:
        with context.session_factory() as session:
            set_active(session, contact_id, True)
            session.commit()
    return contact_id


def _eligible(context, *, alias: str, chat_id: str) -> str:
    return _contact(
        context, alias=alias, chat_id=chat_id, verify=True, consent="granted", active=True
    )


def _contact_id(context, alias: str) -> str:
    with context.session_factory() as session:
        return session.scalar(select(ContactChannel.id).where(ContactChannel.alias == alias))


def _case(context, title: str) -> str:
    with context.session_factory() as session:
        case = Case(title=title, synthetic_notice="Escenario educativo sintético")
        session.add(case)
        session.commit()
        return case.id


def _link(context, contact_id: str, case_id: str, *, authorized: bool) -> None:
    with context.session_factory() as session:
        authorize_case(session, contact_id=contact_id, case_id=case_id, authorized=authorized)
        session.commit()


def _link_row(context, contact_id: str, case_id: str) -> ContactCaseLink | None:
    with context.session_factory() as session:
        return session.get(ContactCaseLink, (contact_id, case_id))


def _row(page: str, alias: str) -> str:
    marker = f">{alias}<"
    index = page.index(marker)
    start = page.rindex("<article", 0, index)
    return page[start : page.index("</article>", index)]


def _checkbox(article: str) -> str:
    match = CHECKBOX.search(article)
    assert match is not None
    return match.group(0)


def test_destinations_search_by_alias_and_chat_id(report_context) -> None:
    _contact(report_context, alias="Operaciones Centro", chat_id="111111111")
    _contact(report_context, alias="Guardia Nocturna", chat_id="222222222")
    route = f"/cases/{report_context.case_id}/destinations"

    with _client(report_context) as client:
        page = client.get(route)
        assert page.status_code == 200
        assert "Operaciones Centro" in page.text
        assert "Guardia Nocturna" in page.text

        by_alias = client.get(route, params={"q": "Operaciones"})
        assert "Operaciones Centro" in by_alias.text
        assert "Guardia Nocturna" not in by_alias.text
        assert 'value="Operaciones"' in by_alias.text

        by_chat = client.get(route, params={"q": "222222222"})
        assert "Guardia Nocturna" in by_chat.text
        assert "Operaciones Centro" not in by_chat.text
        assert 'name="q" value="222222222"' in by_chat.text
        assert "••••2222" in _row(by_chat.text, "Guardia Nocturna")


def test_destinations_pagination_keeps_filters(report_context) -> None:
    for number in range(1, 26):
        _contact(report_context, alias=f"Lote {number:02d}", chat_id=f"7000000{number:03d}")
    route = f"/cases/{report_context.case_id}/destinations"

    with _client(report_context) as client:
        first = client.get(route, params={"q": "Lote", "only": "pending"})
        assert first.status_code == 200
        assert "Lote 01" in first.text
        assert "Lote 20" in first.text
        assert "Lote 21" not in first.text
        assert "?page=2&amp;q=Lote&amp;only=pending" in first.text
        assert "?q=Lote&amp;only=pending&amp;page=1" in first.text

        second = client.get(route, params={"q": "Lote", "only": "pending", "page": 2})
        assert second.status_code == 200
        assert "Lote 21" in second.text
        assert "Lote 25" in second.text
        assert "Lote 20" not in second.text
        assert "?page=1&amp;q=Lote&amp;only=pending" in second.text


def test_authorize_and_withdraw_only_current_case(report_context) -> None:
    contact_id = _eligible(report_context, alias="Operaciones", chat_id="123456789")
    other_case = _case(report_context, "Caso secundario")
    _link(report_context, contact_id, other_case, authorized=True)
    route = f"/cases/{report_context.case_id}/destinations"
    action = f"/cases/{report_context.case_id}/contacts/{contact_id}"

    with _client(report_context) as client:
        page = client.get(route)
        assert "checked" not in _checkbox(_row(page.text, "Operaciones"))

        granted = client.post(action, data={"authorized": "on"}, headers=ORIGIN)
        assert granted.status_code == 200
        link = _link_row(report_context, contact_id, report_context.case_id)
        assert link is not None and link.authorized is True
        untouched = _link_row(report_context, contact_id, other_case)
        assert untouched is not None and untouched.authorized is True
        assert "checked" in _checkbox(_row(client.get(route).text, "Operaciones"))

        withdrawn = client.post(action, data={}, headers=ORIGIN)
        assert withdrawn.status_code == 200
        link = _link_row(report_context, contact_id, report_context.case_id)
        assert link is not None and link.authorized is False
        untouched = _link_row(report_context, contact_id, other_case)
        assert untouched is not None and untouched.authorized is True
        assert "checked" not in _checkbox(_row(client.get(route).text, "Operaciones"))


def test_checkbox_reflects_persisted_authorization(report_context) -> None:
    contact_id = _eligible(report_context, alias="Operaciones", chat_id="123456789")
    _link(report_context, contact_id, report_context.case_id, authorized=False)
    route = f"/cases/{report_context.case_id}/destinations"

    with _client(report_context) as client:
        article = _row(client.get(route).text, "Operaciones")
        assert "checked" not in _checkbox(article)
        assert "No elegible: No autorizado para este caso" in article

        _link(report_context, contact_id, report_context.case_id, authorized=True)
        article = _row(client.get(route).text, "Operaciones")
        assert "checked" in _checkbox(article)
        assert "No elegible" not in article


def test_destinations_show_eligibility_reasons(report_context) -> None:
    _contact(report_context, alias="Sin Verificar", chat_id="111111111")
    _contact(report_context, alias="Sin Consentimiento", chat_id="222222222", verify=True)
    _eligible(report_context, alias="Inactivo", chat_id="333333333")
    _eligible(report_context, alias="Autorizable", chat_id="444444444")
    with report_context.session_factory() as session:
        set_active(session, _contact_id(report_context, "Inactivo"), False)
        session.commit()
    route = f"/cases/{report_context.case_id}/destinations"

    with _client(report_context) as client:
        text = client.get(route).text
        assert "No elegible: Contacto sin verificar o inactivo" in _row(text, "Sin Verificar")
        assert "No elegible: Falta consentimiento" in _row(text, "Sin Consentimiento")
        assert "No elegible: Contacto sin verificar o inactivo" in _row(text, "Inactivo")
        assert "No elegible: No autorizado para este caso" in _row(text, "Autorizable")


def test_only_pending_excludes_authorized_links(report_context) -> None:
    granted = _eligible(report_context, alias="Con Permiso", chat_id="111111111")
    declined = _eligible(report_context, alias="Retirado", chat_id="222222222")
    _eligible(report_context, alias="Sin Vincular", chat_id="333333333")
    _link(report_context, granted, report_context.case_id, authorized=True)
    _link(report_context, declined, report_context.case_id, authorized=False)
    route = f"/cases/{report_context.case_id}/destinations"

    with _client(report_context) as client:
        pending = client.get(route, params={"only": "pending"})
        assert "Retirado" in pending.text
        assert "Sin Vincular" in pending.text
        assert "Con Permiso" not in pending.text
        assert "checked" not in _checkbox(_row(pending.text, "Retirado"))
        assert "?only=pending" in pending.text

        authorized = client.get(route, params={"only": "authorized"})
        assert "checked" in _checkbox(_row(authorized.text, "Con Permiso"))
        assert "Retirado" not in authorized.text
        assert "Sin Vincular" not in authorized.text


def test_ineligible_contacts_never_available_for_delivery(report_context) -> None:
    unverified = _contact(report_context, alias="Sin Verificar", chat_id="111111111")
    no_consent = _contact(
        report_context, alias="Sin Consentimiento", chat_id="222222222", verify=True
    )
    active = _eligible(report_context, alias="Activo", chat_id="333333333")
    route = f"/cases/{report_context.case_id}/destinations"

    with report_context.session_factory() as session:
        assert eligible_contacts(session, report_context.case_id) == []
        for contact_id, reason in (
            (unverified, "contact_unverified"),
            (no_consent, "consent_missing"),
            (active, "case_not_authorized"),
        ):
            assert (
                eligibility_error(
                    session,
                    contact=get_contact(session, contact_id),
                    case_id=report_context.case_id,
                )
                == reason
            )

    _link(report_context, active, report_context.case_id, authorized=True)
    with report_context.session_factory() as session:
        assert [contact.id for contact in eligible_contacts(session, report_context.case_id)] == [
            active
        ]
    with _client(report_context) as client:
        assert "checked" in _checkbox(_row(client.get(route).text, "Activo"))


def test_destination_page_load_is_bounded(report_context) -> None:
    statements: list[str] = []

    def _listener(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    route = f"/cases/{report_context.case_id}/destinations"
    with _client(report_context) as client:
        engine = client.app.state.session_factory.kw["bind"]
        event.listen(engine, "before_cursor_execute", _listener)
        try:
            for number in range(1, 4):
                _contact(report_context, alias=f"Lote {number:02d}", chat_id=f"8000000{number:03d}")
            statements.clear()
            client.get(route)
            small = len(statements)

            for number in range(4, 26):
                _contact(report_context, alias=f"Lote {number:02d}", chat_id=f"8000000{number:03d}")
            statements.clear()
            client.get(route)
            large = len(statements)
        finally:
            event.remove(engine, "before_cursor_execute", _listener)

    assert large == small
    assert small >= 2


def test_authorize_from_destinations_redirects_back_with_filters(report_context) -> None:
    contact_id = _eligible(report_context, alias="Operaciones", chat_id="123456789")
    action = f"/cases/{report_context.case_id}/contacts/{contact_id}"
    route = f"/cases/{report_context.case_id}/destinations"

    with _client(report_context) as client:
        redirected = client.post(
            f"{action}?q=Operaciones",
            data={"authorized": "on", "next": "destinations"},
            headers=ORIGIN,
            follow_redirects=False,
        )
        assert redirected.status_code == 303
        location = redirected.headers["location"]
        assert location.startswith(route)
        assert "q=Operaciones" in location

        followed = client.get(location)
        assert followed.status_code == 200
        assert "checked" in _checkbox(_row(followed.text, "Operaciones"))

        unchanged = client.post(action, data={"authorized": "on"}, headers=ORIGIN)
        assert unchanged.status_code == 200
        assert "Contactos registrados" in unchanged.text


def test_destination_empty_states(report_context) -> None:
    route = f"/cases/{report_context.case_id}/destinations"

    with _client(report_context) as client:
        empty = client.get(route)
        assert empty.status_code == 200
        assert "Sin contactos registrados" in empty.text

        _contact(report_context, alias="Operaciones", chat_id="123456789")
        no_match = client.get(route, params={"q": "Sin coincidencias"})
        assert "Sin contactos para esta búsqueda" in no_match.text
