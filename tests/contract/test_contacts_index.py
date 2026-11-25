"""Contacts index without per-case expansion and the on-demand links view."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import event
from tests.fixtures.notifications import code_from_stub

from secguard_advisor.db.models import Case, ContactCaseLink
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.contacts import (
    authorize_case,
    create_contact,
    set_consent,
)
from secguard_advisor.notifications.verification import confirm_verification, start_verification
from secguard_advisor.web.app import create_app


def _client(context) -> TestClient:
    return TestClient(create_app(context.settings, ollama_probe=lambda: False))


def _contact(
    context,
    *,
    alias: str,
    chat_id: str,
    verify: bool = False,
    consent: str | None = None,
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
    return contact_id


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


def test_index_shows_link_count_without_per_case_forms(report_context) -> None:
    first = _contact(report_context, alias="Operaciones", chat_id="123456789")
    second = _contact(report_context, alias="Guardia", chat_id="987654321")
    other_case = _case(report_context, "Caso secundario")
    _link(report_context, first, report_context.case_id, authorized=True)
    _link(report_context, first, other_case, authorized=True)

    with _client(report_context) as client:
        page = client.get("/settings/contacts")
        assert page.status_code == 200
        text = page.text
        assert 'name="authorized"' not in text
        assert f"/cases/{report_context.case_id}/contacts/" not in text
        assert f"/cases/{other_case}/contacts/" not in text
        assert "Caso ficticio 006" not in text
        assert "Caso secundario" not in text
        assert f'href="/settings/contacts/{first}/links"' in text
        assert f'href="/settings/contacts/{second}/links"' in text
        assert "Ver vinculaciones" in text
        assert ">2</span> vinculaciones registradas" in text
        assert ">0</span> vinculaciones registradas" in text


def test_links_view_lists_only_persisted_links(report_context) -> None:
    contact_id = _contact(report_context, alias="Operaciones", chat_id="123456789")
    granted = _case(report_context, "Caso autorizado")
    declined = _case(report_context, "Caso no autorizado")
    _case(report_context, "Caso sin vinculación")
    _link(report_context, contact_id, granted, authorized=True)
    _link(report_context, contact_id, declined, authorized=False)
    created_at = _link_row(report_context, contact_id, granted).created_at

    with _client(report_context) as client:
        page = client.get(f"/settings/contacts/{contact_id}/links")
        assert page.status_code == 200
        text = page.text
        assert "Caso autorizado" in text
        assert "Caso no autorizado" in text
        assert "Caso sin vinculación" not in text
        assert text.count(">Autorizado</span>") == 1
        assert text.count(">No autorizado</span>") == 1
        assert created_at[:10] in text
        assert "Operaciones" in text
        assert 'name="authorized"' not in text


def test_links_view_search_filters_by_case_title(report_context) -> None:
    contact_id = _contact(report_context, alias="Operaciones", chat_id="123456789")
    _link(report_context, contact_id, _case(report_context, "Alfa Operaciones"), authorized=True)
    _link(report_context, contact_id, _case(report_context, "Beta Ventas"), authorized=True)

    with _client(report_context) as client:
        filtered = client.get(f"/settings/contacts/{contact_id}/links", params={"q": "Ventas"})
        assert filtered.status_code == 200
        assert "Beta Ventas" in filtered.text
        assert "Alfa Operaciones" not in filtered.text
        assert 'value="Ventas"' in filtered.text

        empty = client.get(
            f"/settings/contacts/{contact_id}/links", params={"q": "Sin coincidencias"}
        )
        assert "No hay vinculaciones que coincidan con la búsqueda." in empty.text


def test_links_view_paginates_and_keeps_query(report_context) -> None:
    contact_id = _contact(report_context, alias="Operaciones", chat_id="123456789")
    for number in range(1, 26):
        case_id = _case(report_context, f"Lote {number:02d}")
        _link(report_context, contact_id, case_id, authorized=True)

    with _client(report_context) as client:
        first = client.get(f"/settings/contacts/{contact_id}/links", params={"q": "Lote"})
        assert first.status_code == 200
        assert "Lote 01" in first.text
        assert "Lote 20" in first.text
        assert "Lote 21" not in first.text
        assert "?page=2&amp;q=Lote" in first.text

        second = client.get(
            f"/settings/contacts/{contact_id}/links", params={"q": "Lote", "page": 2}
        )
        assert second.status_code == 200
        assert "Lote 21" in second.text
        assert "Lote 25" in second.text
        assert "Lote 20" not in second.text
        assert "?page=1&amp;q=Lote" in second.text


def test_links_view_empty_state(report_context) -> None:
    contact_id = _contact(report_context, alias="Operaciones", chat_id="123456789")

    with _client(report_context) as client:
        page = client.get(f"/settings/contacts/{contact_id}/links")
        assert page.status_code == 200
        assert "Este contacto no tiene vinculaciones registradas." in page.text


def test_contacts_index_load_is_bounded(report_context) -> None:
    statements: list[str] = []

    def _listener(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    with _client(report_context) as client:
        engine = client.app.state.session_factory.kw["bind"]
        event.listen(engine, "before_cursor_execute", _listener)
        try:
            for number in range(1, 4):
                _contact(report_context, alias=f"Lote {number:02d}", chat_id=f"6000000{number:03d}")
            statements.clear()
            client.get("/settings/contacts")
            small = len(statements)

            for number in range(4, 26):
                _contact(report_context, alias=f"Lote {number:02d}", chat_id=f"6000000{number:03d}")
            statements.clear()
            client.get("/settings/contacts")
            large = len(statements)
        finally:
            event.remove(engine, "before_cursor_execute", _listener)

    assert large == small
    assert small == 2
