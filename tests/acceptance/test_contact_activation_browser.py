"""Browser acceptance for contact activation and case authorization forms."""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from tests.fixtures.notifications import code_from_stub

from secguard_advisor.db.models import ContactCaseLink, ContactChannel
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.contacts import create_contact, set_consent
from secguard_advisor.notifications.verification import confirm_verification, start_verification
from secguard_advisor.web.app import create_app

pytestmark = pytest.mark.integration
EVIDENCE = Path("docs/evidencia/ajuste-activacion-contactos")


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _new_contact(context, *, alias: str, chat_id: str, verify: bool, consent: str | None) -> str:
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
                session,
                contact_id=contact_id,
                code=code_from_stub(transport),
                verified_by="Prueba navegador",
            )
            session.commit()
    if consent is not None:
        with context.session_factory() as session:
            set_consent(session, contact_id, consent, declared_by="Prueba navegador")
            session.commit()
    return contact_id


def _row(context, contact_id: str) -> ContactChannel:
    with context.session_factory() as session:
        contact = session.get(ContactChannel, contact_id)
        assert contact is not None
        return contact


def _link(context, contact_id: str, case_id: str) -> ContactCaseLink | None:
    with context.session_factory() as session:
        return session.get(ContactCaseLink, (contact_id, case_id))


def _submit(page, form_selector: str) -> None:
    with page.expect_navigation(wait_until="networkidle"):
        page.locator(f"{form_selector} button[type='submit']").first.click()


def test_contact_activation_and_case_link_in_browser(report_context) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    verified_id = _new_contact(
        report_context,
        alias="Operaciones demo",
        chat_id="123456789",
        verify=True,
        consent="granted",
    )
    unverified_id = _new_contact(
        report_context,
        alias="Destino pendiente",
        chat_id="987654321",
        verify=False,
        consent=None,
    )
    transport = StubTelegramTransport()
    app = create_app(report_context.settings, ollama_probe=lambda: False)
    app.state.telegram_transport = transport
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started
    base = f"http://127.0.0.1:{port}"
    status_form = f'form[action="/settings/contacts/{verified_id}/status"]'
    link_form = f'form[action^="/cases/{report_context.case_id}/contacts/{verified_id}"]'
    destinations = f"{base}/cases/{report_context.case_id}/destinations"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1100})
            page.goto(f"{base}/settings/contacts", wait_until="networkidle")

            status_select = page.locator(f"{status_form} select[name='status']")
            assert status_select.input_value() == "verified"
            assert status_select.evaluate("el => el.options[el.selectedIndex].disabled") is False

            other_select = page.locator(
                f'form[action="/settings/contacts/{unverified_id}/status"] select[name="status"]'
            )
            assert other_select.input_value() == "unverified"
            assert (
                other_select.evaluate(
                    "el => Array.from(el.options).find(o => o.value === 'verified').disabled"
                )
                is True
            )

            page.goto(destinations, wait_until="networkidle")
            assert page.locator(f"{link_form} input[name='authorized']").is_checked() is False

            page.goto(f"{base}/settings/contacts", wait_until="networkidle")
            page.locator(f"{status_form} input[name='active']").check()
            _submit(page, status_form)
            assert "Estado actualizado." in page.text_content("body")
            assert "No se activa un contacto sin verificar" not in page.text_content("body")
            after = _row(report_context, verified_id)
            assert after.active is True
            assert after.status == "verified"
            assert after.verified_at is not None

            page.goto(destinations, wait_until="networkidle")
            page.locator(f"{link_form} input[name='authorized']").check()
            _submit(page, link_form)
            assert "/destinations" in page.url
            link = _link(report_context, verified_id, report_context.case_id)
            assert link is not None and link.authorized is True

            page.reload(wait_until="networkidle")
            assert page.locator(f"{link_form} input[name='authorized']").is_checked() is True
            page.goto(f"{base}/settings/contacts", wait_until="networkidle")
            assert page.locator(f"{status_form} select[name='status']").input_value() == "verified"
            assert (
                page.locator(f'form[action^="/cases/"][action$="/contacts/{verified_id}"]').count()
                == 0
            )
            page.screenshot(path=str(EVIDENCE / "contactos-activados.png"), full_page=True)

            page.goto(destinations, wait_until="networkidle")
            page.locator(f"{link_form} input[name='authorized']").uncheck()
            _submit(page, link_form)
            link = _link(report_context, verified_id, report_context.case_id)
            assert link is not None and link.authorized is False

            page.reload(wait_until="networkidle")
            assert page.locator(f"{link_form} input[name='authorized']").is_checked() is False

            page.goto(f"{base}/settings/contacts", wait_until="networkidle")

            page.locator(f"{status_form} input[name='active']").uncheck()
            _submit(page, status_form)
            assert _row(report_context, verified_id).active is False
            assert _row(report_context, verified_id).status == "verified"
            page.screenshot(path=str(EVIDENCE / "contactos-desactivados.png"), full_page=True)
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
