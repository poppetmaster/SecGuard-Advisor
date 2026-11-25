"""Playwright acceptance for navigation, vulnerabilities and destinations (S1-S7).

Runs against a real Chrome with a temporary SQLite store: 60 fictional Qualys rows in a
confirmed snapshot, two verified and consented contacts and a second empty case. No
network beyond ``127.0.0.1``, no Telegram send and no paid call.
"""

from __future__ import annotations

import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import uvicorn
from playwright.sync_api import Locator, Page, sync_playwright
from tests.fixtures.notifications import code_from_stub
from tests.fixtures.qualys import (
    EXPLOITABILITY_POSITIVE,
    MALWARE_POSITIVE,
    make_row,
    write_csv,
)

from secguard_advisor.db.models import Case, ContactCaseLink
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.contacts import (
    create_contact,
    set_active,
    set_consent,
)
from secguard_advisor.notifications.verification import confirm_verification, start_verification
from secguard_advisor.vulnerabilities.service import QualysImportService
from secguard_advisor.web.app import create_app

pytestmark = pytest.mark.integration
EVIDENCE = Path("docs/evidencia/ajuste-ux")

# (count, Vuln Status, Exploitability, Associated Malware, Severity) -> 60 fictional rows.
# Severity: 54 rows level 4 and 6 rows level 5. Clarify: 4 unknown status, 4 indeterminate
# exploitability, 4 indeterminate malware and 9 affected records (each counted once).
ROW_PLAN: tuple[tuple[int, str, str, str, int], ...] = (
    (36, "Active", "None", "None", 4),
    (8, "Active", EXPLOITABILITY_POSITIVE, "None", 4),
    (5, "Active", "None", MALWARE_POSITIVE, 4),
    (2, "Active", EXPLOITABILITY_POSITIVE, MALWARE_POSITIVE, 5),
    (3, "Unknown", "None", "None", 5),
    (2, "Active", "", "None", 4),
    (2, "Active", "None", "", 4),
    (1, "Unknown", "", "", 5),
    (1, "Active", "", "", 4),
)

CLARIFY = {
    "unknown_status": "4",
    "not_provided": "6",
    "unrecognized": "0",
    "total": "9",
}

REPORT_PHRASE = "La vista web y el PDF consumen el mismo dataset calculado en SQLite"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _csv_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    number = 0
    for count, status, exploitability, malware, severity in ROW_PLAN:
        for _ in range(count):
            number += 1
            asset = (
                "aaa-activo-con-nombre-muy-largo-para-forzar-truncado.example"
                if number == 1
                else f"activo-{number:02d}.example"
            )
            title = (
                "Hallazgo ficticio con un título deliberadamente largo para comprobar el truncado"
                if number == 1
                else f"Hallazgo ficticio {number:02d}"
            )
            rows.append(
                make_row(
                    **{
                        "FQDN": asset,
                        "DNS": asset,
                        "NetBIOS": f"ACTIVO-{number:02d}",
                        "QID": f"90{number:04d}",
                        "Title": title,
                        "Vuln Status": status,
                        "Severity": str(severity),
                        "Exploitability": exploitability,
                        "Associated Malware": malware,
                    }
                )
            )
    return rows


def _stage_and_confirm(tmp_path: Path, context) -> str:
    rows = _csv_rows()
    content = write_csv(tmp_path / "hallazgos-ux-60.csv", rows)
    service = QualysImportService(context.session_factory, context.settings)
    result = service.stage_import(context.case_id, "hallazgos-ux-60.csv", content)
    assert result.import_record.status == "staged"
    confirmed = service.confirm_import(context.case_id, result.import_record.id)
    assert confirmed.import_record.status == "confirmed"
    return confirmed.import_record.id


def _verified_consented_contact(context, *, alias: str, chat_id: str) -> str:
    transport = StubTelegramTransport()
    with context.session_factory() as session:
        contact = create_contact(session, alias=alias, chat_id=chat_id)
        session.commit()
        contact_id = contact.id
    with context.session_factory() as session:
        start_verification(session, contact_id=contact_id, transport=transport)
        session.commit()
    with context.session_factory() as session:
        confirm_verification(
            session,
            contact_id=contact_id,
            code=code_from_stub(transport),
            verified_by="Prueba UX",
        )
        set_consent(session, contact_id, "granted", declared_by="Prueba UX")
        set_active(session, contact_id, True)
        session.commit()
    return contact_id


def _case_title(context, case_id: str) -> str:
    with context.session_factory() as session:
        case = session.get(Case, case_id)
        assert case is not None
        return case.title


def _other_case(context, title: str) -> str:
    with context.session_factory() as session:
        case = Case(title=title, synthetic_notice="Escenario educativo sintético")
        session.add(case)
        session.commit()
        return case.id


def _link(context, contact_id: str, case_id: str) -> ContactCaseLink | None:
    with context.session_factory() as session:
        return session.get(ContactCaseLink, (contact_id, case_id))


def _serve(app) -> tuple[uvicorn.Server, threading.Thread, str]:
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started
    base = f"http://127.0.0.1:{port}"
    health_deadline = time.monotonic() + 20
    last_error: Exception | None = None
    while time.monotonic() < health_deadline:
        try:
            with urllib.request.urlopen(f"{base}/healthz", timeout=1) as response:
                if response.status == 200:
                    return server, thread, base
        except (urllib.error.URLError, OSError) as error:
            last_error = error
        time.sleep(0.05)
    raise AssertionError(f"la aplicación no respondió en /healthz: {last_error}")


class _Watch:
    """Collect console errors, page errors and non-local requests for every page."""

    def __init__(self, base: str) -> None:
        self.base = base
        self.console_errors: list[str] = []
        self.page_errors: list[str] = []
        self.external: list[str] = []

    def attach(self, page: Page) -> None:
        page.on("console", self._on_console)
        page.on("pageerror", self._on_pageerror)
        page.on("request", self._on_request)

    def _on_console(self, message) -> None:
        if message.type == "error":
            self.console_errors.append(f"{message.location.get('url', '')}: {message.text}")

    def _on_pageerror(self, error) -> None:
        self.page_errors.append(str(error))

    def _on_request(self, request) -> None:
        url = request.url
        if url.startswith(("http://", "https://")) and not url.startswith(self.base):
            self.external.append(url)


def _nav_link(page: Page, scope: str) -> Locator:
    return page.locator(f"{scope} nav[aria-label='Navegación principal'] a[aria-current='page']")


def _assert_active_entry(page: Page, expected_label: str, href_suffix: str) -> None:
    """Each rendered menu highlights exactly one entry: the expected one."""
    for scope in ("aside", "#mobile-nav"):
        links = _nav_link(page, scope)
        assert links.count() == 1, f"{scope}: se esperaba un enlace activo"
        assert links.first.inner_text().strip() == expected_label
        assert links.first.get_attribute("href").endswith(href_suffix)
    # No other link claims to be the current page (the breadcrumb uses a span).
    assert page.locator("a[aria-current='page']").count() == 2
    crumbs = page.locator("nav[aria-label='Ruta de navegación'] [aria-current='page']")
    assert crumbs.count() == 1
    assert crumbs.first.evaluate("el => el.tagName") == "SPAN"


def _shown_range(first: int, last: int, total: int) -> str:
    """Exact «Mostrando filas N-M de T» text rendered by the table macro, with an en dash."""
    return f"Mostrando filas {first}\u2013{last} de {total}"


def _first_asset(page: Page) -> str:
    cell = page.locator("#vulnerabilities-panel tbody tr").first.locator("td").first
    return cell.inner_text().strip()


def _table_box(page: Page) -> dict:
    return page.evaluate(
        """() => {
          const table = document.querySelector('#vulnerabilities-panel table');
          const container = table.parentElement;
          const thead = table.querySelector('thead');
          const c = container.getBoundingClientRect();
          const h = thead.getBoundingClientRect();
          return {
            containerTop: c.top,
            containerBottom: c.bottom,
            theadTop: h.top,
            theadBottom: h.bottom,
            position: getComputedStyle(thead).position,
            scrollTop: container.scrollTop,
            scrollLeft: container.scrollLeft,
          };
        }"""
    )


def _scroll_table(page: Page, top: int, left: int) -> None:
    page.evaluate(
        """([top, left]) => {
          const table = document.querySelector('#vulnerabilities-panel table');
          const container = table.parentElement;
          container.scrollTop = top;
          container.scrollLeft = left;
        }""",
        [top, left],
    )


def _no_horizontal_overflow(page: Page) -> None:
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"
    ), page.url


def test_ux_navigation_vulnerabilities_and_destinations_browser(
    report_context, tmp_path: Path
) -> None:
    context = report_context
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    case_id = context.case_id
    title = _case_title(context, case_id)
    import_id = _stage_and_confirm(tmp_path, context)
    contact_a = _verified_consented_contact(context, alias="Operaciones UX", chat_id="511111111")
    contact_b = _verified_consented_contact(context, alias="Soporte UX", chat_id="522222222")
    second_case = _other_case(context, "Caso secundario UX")

    transport = StubTelegramTransport()
    app = create_app(context.settings, ollama_probe=lambda: False)
    app.state.telegram_transport = transport
    server, thread, base = _serve(app)
    watch = _Watch(base)

    vuln_url = f"{base}/cases/{case_id}/vulnerabilities"
    destinations_url = f"{base}/cases/{case_id}/destinations"

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            watch.attach(page)

            # --- Desktop navigation -------------------------------------------
            page.goto(vuln_url, wait_until="networkidle")
            assert page.locator("#vulnerabilities-panel").count() == 1

            groups = page.locator("aside nav > div > button[data-nav-accordion]")
            assert groups.count() == 3
            labels = [groups.nth(index).inner_text().strip() for index in range(groups.count())]
            assert labels[0].startswith("Casos")
            # The group label is rendered uppercase by the stylesheet.
            assert labels[1].upper().startswith("CASO ACTUAL") and title in labels[1]
            assert labels[2].startswith("Administración")

            assert page.eval_on_selector_all(
                "aside [data-nav-accordion]", "els => els.every(el => el.type === 'button')"
            )
            assert page.eval_on_selector_all(
                "aside [data-nav-accordion]",
                """els => els.every(
                  el => !!document.getElementById(el.getAttribute('aria-controls'))
                )""",
            )
            assert page.eval_on_selector_all(
                "aside [data-nav-accordion]",
                """els => {
                  const ids = els.map(el => el.getAttribute('aria-controls'));
                  return new Set(ids).size === ids.length;
                }""",
            )

            cases_acc = page.locator("aside [aria-controls='nav-group-cases']")
            assert cases_acc.get_attribute("aria-expanded") == "false"
            assert page.locator("#nav-group-cases").is_visible() is False
            url_before = page.url
            caret_transform = (
                "el => getComputedStyle(el.querySelector('[data-nav-caret]')).transform"
            )
            assert cases_acc.evaluate(caret_transform) == "none"
            cases_acc.click()
            assert cases_acc.get_attribute("aria-expanded") == "true"
            assert page.locator("#nav-group-cases").is_visible() is True
            assert cases_acc.evaluate(caret_transform) != "none"
            assert page.url == url_before
            cases_acc.click()
            assert cases_acc.get_attribute("aria-expanded") == "false"
            assert cases_acc.evaluate(caret_transform) == "none"
            assert page.locator("#nav-group-cases").is_visible() is False
            assert page.url == url_before
            page.screenshot(path=str(EVIDENCE / "01-navegacion-escritorio.png"), full_page=True)

            _assert_active_entry(page, "Registros y carga", f"/cases/{case_id}/vulnerabilities")

            # Keyboard: Tab reaches the accordion, Enter and Space toggle it in place.
            page.locator("header a").first.focus()
            page.keyboard.press("Tab")
            assert page.evaluate("document.activeElement.getAttribute('aria-controls')") == (
                "nav-group-cases"
            )
            page.keyboard.press("Enter")
            assert cases_acc.get_attribute("aria-expanded") == "true"
            assert page.evaluate("document.activeElement.getAttribute('aria-controls')") == (
                "nav-group-cases"
            )
            page.keyboard.press("Space")
            assert cases_acc.get_attribute("aria-expanded") == "false"
            assert page.evaluate("document.activeElement.getAttribute('aria-controls')") == (
                "nav-group-cases"
            )

            # The sidebar lists no case title other than the current one.
            sidebar_text = page.locator("aside").inner_text()
            assert title in sidebar_text
            assert "Caso secundario UX" not in sidebar_text

            # --- Vulnerabilities cards, table and pagination -------------------
            assert (
                page.locator("#clarify-title").inner_text().strip()
                == "Información disponible del reporte"
            )
            assert (
                page.locator("[data-metric-card='total']").get_attribute("data-metric-value")
                == "60"
            )
            assert "Instantánea completa" in page.locator("[data-metric-card='total']").inner_text()
            panel = page.locator("section[aria-labelledby='clarify-title']")
            panel_text = panel.inner_text()
            assert "Un campo vacío no confirma ni descarta explotabilidad o malware." in panel_text
            assert "Puedes continuar con el análisis y generar el informe." in panel_text
            assert "Alcance: instantánea completa" in panel_text
            assert "no se obtiene sumándolas" in panel_text
            observed_clarify = {
                key: panel.locator(f"[data-clarify='{key}']").inner_text().split(" ")[0]
                for key in CLARIFY
            }
            assert observed_clarify == CLARIFY
            actions = panel.locator("[data-clarify-actions]")
            assert actions.get_attribute("open") is None
            actions.locator("summary").click()
            assert actions.get_attribute("open") is not None
            actions_text = actions.inner_text()
            assert "Revisar los registros filtrados" in actions_text
            assert "no consulta Qualys" in actions_text
            assert panel.locator("a[href*='reason=not_provided']").count() == 1
            assert panel.locator("a[href*='reason=unrecognized']").count() == 1
            assert panel.locator("a[href*='status_group=manual_review']").count() == 1
            page.locator("[data-metric-card='total']").scroll_into_view_if_needed()
            page.screenshot(path=str(EVIDENCE / "03-vulnerabilidades-tarjetas.png"))
            panel.screenshot(path=str(EVIDENCE / "09-informacion-reporte.png"))

            # The category link filters exactly the records the panel counted.
            panel.locator("a[href*='reason=not_provided']").click()
            page.wait_for_load_state("networkidle")
            assert "reason=not_provided" in page.url
            assert "import_id=" in page.url
            filtered = page.locator("body").inner_text()
            assert "Información: Datos no proporcionados" in filtered
            assert "Mostrando filas 1\N{EN DASH}6 de 6" in filtered
            page.goto(vuln_url, wait_until="networkidle")
            assert page.locator("#vulnerabilities-panel").count() == 1

            # Opening the sibling "Casos" group above closed the case tree; reopen it so the
            # nested vulnerabilities group is reachable again.
            if (
                page.locator("aside [aria-controls='nav-group-case']").get_attribute(
                    "aria-expanded"
                )
                != "true"
            ):
                page.locator("aside [aria-controls='nav-group-case']").click()
            assert (
                page.locator("aside [aria-controls='nav-group-case']").get_attribute(
                    "aria-expanded"
                )
                == "true"
            )

            # The vulnerabilities group toggles without leaving the section.
            vuln_group = page.locator("aside [aria-controls='nav-group-vulnerabilities']")
            assert vuln_group.get_attribute("aria-expanded") == "true"
            vuln_group.click()
            assert vuln_group.get_attribute("aria-expanded") == "false"
            assert page.locator("#nav-group-vulnerabilities").is_visible() is False
            assert page.url == vuln_url
            page.locator("aside").screenshot(
                path=str(EVIDENCE / "02-acordeon-vulnerabilidades.png")
            )
            vuln_group.click()
            assert vuln_group.get_attribute("aria-expanded") == "true"
            assert page.locator("#nav-group-vulnerabilities").is_visible() is True

            # Sibling groups are exclusive; the nested group never closes its ancestor.
            cases_acc = page.locator("aside [aria-controls='nav-group-cases']")
            case_acc = page.locator("aside [aria-controls='nav-group-case']")
            admin_acc = page.locator("aside [aria-controls='nav-group-administration']")
            assert case_acc.get_attribute("aria-expanded") == "true"
            assert cases_acc.get_attribute("aria-expanded") == "false"
            cases_acc.click()
            assert cases_acc.get_attribute("aria-expanded") == "true"
            assert case_acc.get_attribute("aria-expanded") == "false"
            assert page.locator("#nav-group-case").is_visible() is False
            assert page.url == vuln_url
            page.locator("aside").screenshot(path=str(EVIDENCE / "10-acordeon-exclusivo.png"))
            case_acc.click()
            assert case_acc.get_attribute("aria-expanded") == "true"
            assert cases_acc.get_attribute("aria-expanded") == "false"
            admin_acc.click()
            assert admin_acc.get_attribute("aria-expanded") == "true"
            assert case_acc.get_attribute("aria-expanded") == "false"
            admin_acc.click()
            assert admin_acc.get_attribute("aria-expanded") == "false"
            case_acc.click()
            assert case_acc.get_attribute("aria-expanded") == "true"
            assert vuln_group.get_attribute("aria-expanded") == "true"
            vuln_group.click()
            assert vuln_group.get_attribute("aria-expanded") == "false"
            assert case_acc.get_attribute("aria-expanded") == "true"
            vuln_group.click()

            before = _table_box(page)
            assert before["position"] == "sticky"
            container_style = page.evaluate(
                """() => {
                  const table = document.querySelector('#vulnerabilities-panel table');
                  const container = table.parentElement;
                  const style = getComputedStyle(container);
                  return {
                    maxHeight: style.maxHeight,
                    overflow: style.overflow,
                    width: container.clientWidth,
                    content: container.scrollWidth,
                  };
                }"""
            )
            assert container_style["maxHeight"] != "none"
            assert container_style["overflow"] in {"auto", "scroll"}
            assert container_style["content"] > container_style["width"]
            _scroll_table(page, 200, 80)
            after = _table_box(page)
            assert after["scrollTop"] == 200
            assert after["scrollLeft"] == 80
            assert abs(after["theadTop"] - before["theadTop"]) <= 1
            assert after["theadTop"] >= after["containerTop"] - 1
            assert after["theadBottom"] <= after["containerBottom"]
            assert page.evaluate(
                "document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"
            )
            page.locator("#vulnerabilities-panel table").locator("..").screenshot(
                path=str(EVIDENCE / "04-tabla-desplazada.png")
            )

            _scroll_table(page, 0, 0)
            long_row = page.locator("#vulnerabilities-panel tbody tr").filter(
                has_text="aaa-activo-con-nombre-muy-largo"
            )
            assert long_row.count() == 1
            asset_details = long_row.first.locator("details").first
            assert "aaa-activo-con-nombre-muy-largo" in asset_details.inner_text()
            asset_details.locator("summary").click()
            assert "aaa-activo-con-nombre-muy-largo-para-forzar-truncado.example" in (
                asset_details.inner_text()
            )

            first_asset = _first_asset(page)
            assert first_asset
            assert page.locator("#vulnerabilities-panel tbody tr").count() == 50
            assert _shown_range(1, 50, 60) in page.inner_text("#vulnerabilities-panel")
            with page.expect_navigation(wait_until="networkidle"):
                page.locator("#vulnerabilities-panel a:has-text('Siguiente')").click()
            query = parse_qs(urlparse(page.url).query)
            assert query["page"] == ["2"]
            assert query["import_id"] == [import_id]
            second_asset = _first_asset(page)
            assert second_asset and second_asset != first_asset
            assert page.locator("#vulnerabilities-panel tbody tr").count() == 10
            assert _shown_range(51, 60, 60) in page.inner_text("#vulnerabilities-panel")
            with page.expect_navigation(wait_until="networkidle"):
                page.locator("#vulnerabilities-panel a:has-text('Anterior')").click()
            assert _first_asset(page) == first_asset
            assert page.locator("#vulnerabilities-panel tbody tr").count() == 50
            assert _shown_range(1, 50, 60) in page.inner_text("#vulnerabilities-panel")

            # Filter survives pagination and a reload.
            page.goto(f"{vuln_url}?severity_level=4", wait_until="networkidle")
            assert "Filtros activos" in page.locator("[data-metric-card='total']").inner_text()
            assert _shown_range(1, 50, 54) in page.inner_text("#vulnerabilities-panel")
            assert page.locator("#severity_level").input_value() == "4"
            filtered_first = _first_asset(page)
            with page.expect_navigation(wait_until="networkidle"):
                page.locator("#vulnerabilities-panel a:has-text('Siguiente')").click()
            filtered = parse_qs(urlparse(page.url).query)
            assert filtered["page"] == ["2"]
            assert filtered["severity_level"] == ["4"]
            assert filtered["import_id"] == [import_id]
            assert _first_asset(page) != filtered_first
            assert page.locator("#vulnerabilities-panel tbody tr").count() == 4
            assert _shown_range(51, 54, 54) in page.inner_text("#vulnerabilities-panel")
            page.reload(wait_until="networkidle")
            assert parse_qs(urlparse(page.url).query)["severity_level"] == ["4"]
            assert page.locator("#severity_level").input_value() == "4"
            assert _shown_range(51, 54, 54) in page.inner_text("#vulnerabilities-panel")
            with page.expect_navigation(wait_until="networkidle"):
                page.locator("#vulnerabilities-panel a:has-text('Anterior')").click()
            assert _shown_range(1, 50, 54) in page.inner_text("#vulnerabilities-panel")
            assert _first_asset(page) == filtered_first

            # --- Active entry on every menu route ------------------------------
            for path, label in (
                (f"/cases/{case_id}/reports", "Informe ejecutivo"),
                (f"/cases/{case_id}/notifications", "Informes y notificaciones"),
                (f"/cases/{case_id}/notification-rules", "Reglas automáticas"),
            ):
                page.goto(f"{base}{path}", wait_until="networkidle")
                assert page.url.rstrip("/").endswith(path)
                _assert_active_entry(page, label, path)

            # Direct visit to the rules page opens its ancestors.
            page.goto(f"{base}/cases/{case_id}/notification-rules", wait_until="networkidle")
            case_acc = page.locator("aside [aria-controls='nav-group-case']")
            vuln_acc = page.locator("aside [aria-controls='nav-group-vulnerabilities']")
            assert case_acc.get_attribute("aria-expanded") == "true"
            assert page.locator("#nav-group-case").is_visible() is True
            assert vuln_acc.get_attribute("aria-expanded") == "true"
            assert page.locator("#nav-group-vulnerabilities").is_visible() is True

            # --- Text cleanup --------------------------------------------------
            page.goto(f"{base}/cases/{case_id}/reports", wait_until="networkidle")
            assert REPORT_PHRASE not in page.text_content("body")
            assert "Escenario educativo" not in page.locator("header").inner_text()
            page.goto(f"{base}/cases/{case_id}", wait_until="networkidle")
            assert "Datos de demostración" in page.text_content("body")
            assert "Escenario educativo" not in page.locator("header").inner_text()

            # --- Destinations and contacts -------------------------------------
            page.goto(destinations_url, wait_until="networkidle")
            assert sorted(page.locator("article h2").all_inner_texts()) == [
                "Operaciones UX",
                "Soporte UX",
            ]

            page.goto(f"{destinations_url}?q=Operaciones", wait_until="networkidle")
            assert page.locator("article h2").all_inner_texts() == ["Operaciones UX"]
            assert page.locator("#destinations-q").input_value() == "Operaciones"

            form_a = f'form[action^="/cases/{case_id}/contacts/{contact_a}"]'
            page.goto(destinations_url, wait_until="networkidle")
            assert page.locator(f"{form_a} input[name='authorized']").is_checked() is False
            page.locator(f"{form_a} input[name='authorized']").check()
            with (
                page.expect_response(
                    lambda response: (
                        response.request.method == "POST" and f"/{contact_a}" in response.url
                    )
                ) as posted,
                page.expect_navigation(wait_until="networkidle"),
            ):
                page.locator(f"{form_a} button[type='submit']").click()
            destination_path = f"/cases/{case_id}/destinations"
            assert posted.value.status == 303
            assert urlparse(posted.value.headers["location"]).path == destination_path
            assert urlparse(page.url).path == destination_path
            link = _link(context, contact_a, case_id)
            assert link is not None and link.authorized is True
            page.reload(wait_until="networkidle")
            assert page.locator(f"{form_a} input[name='authorized']").is_checked() is True
            page.screenshot(path=str(EVIDENCE / "05-destinatarios.png"), full_page=True)

            # The other case is not authorized by the same contact.
            page.goto(f"{base}/cases/{second_case}/destinations", wait_until="networkidle")
            second_form = f'form[action^="/cases/{second_case}/contacts/{contact_a}"]'
            assert page.locator(f"{second_form} input[name='authorized']").is_checked() is False
            assert _link(context, contact_a, second_case) is None

            # «Ver vinculaciones» lists only persisted links.
            page.goto(f"{base}/settings/contacts", wait_until="networkidle")
            assert page.locator("form[action^='/cases/']").count() == 0
            assert page.locator("input[name='authorized']").count() == 0
            links_href = page.locator(f"a[href='/settings/contacts/{contact_a}/links']")
            assert links_href.count() == 1
            with page.expect_navigation(wait_until="networkidle"):
                page.click(f"a[href='/settings/contacts/{contact_a}/links']")
            assert page.url == f"{base}/settings/contacts/{contact_a}/links"
            links_body = page.text_content("body")
            assert title in links_body
            assert "Autorizado" in links_body
            assert "Caso secundario UX" not in links_body

            # Withdraw renders unchecked and keeps the link row as not authorized.
            page.goto(destinations_url, wait_until="networkidle")
            page.locator(f"{form_a} input[name='authorized']").uncheck()
            with page.expect_navigation(wait_until="networkidle"):
                page.locator(f"{form_a} button[type='submit']").click()
            link = _link(context, contact_a, case_id)
            assert link is not None and link.authorized is False
            page.reload(wait_until="networkidle")
            assert page.locator(f"{form_a} input[name='authorized']").is_checked() is False
            page.goto(f"{base}/settings/contacts/{contact_a}/links", wait_until="networkidle")
            assert title in page.text_content("body")
            assert "No autorizado" in page.text_content("body")
            assert _link(context, contact_b, case_id) is None

            # --- Mobile drawer, accordions, focus and overflow ------------------
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(vuln_url, wait_until="networkidle")
            _no_horizontal_overflow(page)
            page.click("#nav-toggle")
            assert page.locator("#mobile-nav").is_visible()
            assert page.evaluate("document.activeElement.closest('#mobile-nav') !== null")
            page.screenshot(path=str(EVIDENCE / "06-navegacion-movil-390.png"), full_page=True)
            drawer_acc = page.locator("#mobile-nav [aria-controls='mobile-nav-group-cases']")
            assert drawer_acc.get_attribute("aria-expanded") == "false"
            drawer_acc.click()
            assert drawer_acc.get_attribute("aria-expanded") == "true"
            assert page.locator("#mobile-nav-group-cases").is_visible() is True
            assert page.locator("#mobile-nav").is_visible() is True
            page.keyboard.press("Escape")
            assert page.locator("#mobile-nav").is_visible() is False
            assert page.evaluate("document.activeElement.id") == "nav-toggle"

            for path in (f"/cases/{case_id}/vulnerabilities", f"/cases/{case_id}/destinations"):
                page.goto(f"{base}{path}", wait_until="networkidle")
                _no_horizontal_overflow(page)
            page.goto(f"{base}/settings/contacts", wait_until="networkidle")
            _no_horizontal_overflow(page)

            page.goto(vuln_url, wait_until="networkidle")
            before_mobile = _table_box(page)
            _scroll_table(page, 180, 120)
            after_mobile = _table_box(page)
            assert after_mobile["scrollTop"] == 180
            assert after_mobile["scrollLeft"] == 120
            assert abs(after_mobile["theadTop"] - before_mobile["theadTop"]) <= 1
            _no_horizontal_overflow(page)
            page.screenshot(path=str(EVIDENCE / "08-tabla-movil-390.png"), full_page=True)

            page.set_viewport_size({"width": 320, "height": 640})
            page.goto(vuln_url, wait_until="networkidle")
            _no_horizontal_overflow(page)
            page.click("#nav-toggle")
            assert page.locator("#mobile-nav").is_visible()
            assert page.evaluate("document.activeElement.closest('#mobile-nav') !== null")
            page.screenshot(path=str(EVIDENCE / "07-navegacion-movil-320.png"), full_page=True)
            page.keyboard.press("Escape")
            assert page.locator("#mobile-nav").is_visible() is False
            assert page.evaluate("document.activeElement.id") == "nav-toggle"
            for path in (f"/cases/{case_id}/destinations", "/settings/contacts"):
                page.goto(f"{base}{path}", wait_until="networkidle")
                _no_horizontal_overflow(page)

            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)

    assert watch.console_errors == []
    assert watch.page_errors == []
    assert watch.external == []
