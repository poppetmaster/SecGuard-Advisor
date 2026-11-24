"""Browser acceptance for automatic rules: activate, confirm and review."""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from tests.fixtures.notifications import FIXTURES, make_eligible_contact

from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.vulnerabilities.service import QualysImportService
from secguard_advisor.web.app import create_app

pytestmark = pytest.mark.integration
EVIDENCE = Path("docs/evidencia/006-corte-c")


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _stage(report_context) -> str:
    service = QualysImportService(report_context.session_factory, report_context.settings)
    result = service.stage_import(
        report_context.case_id,
        "qualys_synthetic_valid.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
        manifest_path=FIXTURES / "qualys_synthetic_manifest.json",
    )
    return result.import_record.id


def test_rules_and_automatic_delivery_browser(report_context) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    contact, _ = make_eligible_contact(report_context, alias="Operaciones", chat_id="123456789")
    import_id = _stage(report_context)
    transport = StubTelegramTransport()
    app = create_app(report_context.settings, ollama_probe=lambda: False)
    app.state.telegram_transport = transport
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started
    base = f"http://127.0.0.1:{port}"
    rules_url = f"{base}/cases/{report_context.case_id}/notification-rules"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.goto(rules_url, wait_until="networkidle")
            assert contact.alias in page.text_content("body")
            assert "123456789" not in page.text_content("body")
            assert "••••" in page.text_content("body")
            page.fill("input[name='author_declared']", "Responsable")
            page.click("button:has-text('Guardar borrador')")
            page.wait_for_url("**created=**", timeout=30000)
            assert "Borrador (desactivada)" in page.text_content("body")

            with page.expect_response(
                lambda response: "/activate" in response.url and response.request.method == "POST"
            ):
                page.click("button:has-text('Activar regla')")
            page.wait_for_load_state("networkidle")
            body = page.text_content("body")
            assert "Activa" in body
            assert "Autorización previa vigente" in body
            page.screenshot(path=str(EVIDENCE / "rules-desktop.png"), full_page=True)

            page.goto(
                f"{base}/cases/{report_context.case_id}/vulnerabilities/imports/{import_id}",
                wait_until="networkidle",
            )
            with page.expect_response(
                lambda response: "/confirm" in response.url and response.request.method == "POST",
                timeout=60000,
            ) as confirm_response:
                page.click("button:has-text('Confirmar importación')")
            assert confirm_response.value.status in {200, 303}

            page.goto(
                f"{base}/cases/{report_context.case_id}/notifications",
                wait_until="networkidle",
            )
            body = page.text_content("body")
            assert "Aceptado por Telegram" in body
            assert "Automático" in body
            assert "no equivale a entregado" in body.lower()
            assert "123456789" not in body
            page.screenshot(path=str(EVIDENCE / "automatic-history-desktop.png"), full_page=True)

            page.goto(rules_url, wait_until="networkidle")
            with page.expect_navigation(wait_until="networkidle"):
                page.click("button:has-text('Procesar evaluaciones pendientes')")
            body = page.text_content("body")
            assert "No había evaluaciones pendientes" in body
            assert "Recupera una vez las reclamaciones vencidas" in body
            page.screenshot(path=str(EVIDENCE / "rules-process-desktop.png"), full_page=True)

            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(rules_url, wait_until="networkidle")
            body = page.text_content("body")
            assert "Reglas automáticas" in body
            assert "Activa" in body
            page.screenshot(path=str(EVIDENCE / "rules-mobile.png"), full_page=True)
            page.click("#nav-toggle")
            assert page.locator("#mobile-nav").is_visible()
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)

    assert sum(1 for call in transport.calls if call.method == "send_message") == 1
    assert sum(1 for call in transport.calls if call.method == "send_document") == 1
