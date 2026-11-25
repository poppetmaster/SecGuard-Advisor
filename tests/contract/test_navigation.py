"""Contrato de navegación: menú jerárquico, secciones y rutas de presentación."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.fixtures.corpus import create_case, seed_document
from tests.fixtures.fakes import FakeEmbedder
from tests.fixtures.qdrant import embedded_index
from tests.fixtures.report_fixtures import build_report_context

from secguard_advisor.config import Settings
from secguard_advisor.db.base import Base
from secguard_advisor.db.engine import create_engine_for_url, create_session_factory
from secguard_advisor.reports.service import create_report_version
from secguard_advisor.web.app import create_app

ORIGIN = {"Origin": "http://testserver"}
HTMX = {**ORIGIN, "HX-Request": "true"}

SIDEBAR_ORDER = (
    "Casos",
    "Listado de casos",
    "Nuevo caso",
    "Caso actual",
    "Resumen",
    "Documentos",
    "Consulta documental",
    "Vulnerabilidades",
    "Registros y carga",
    "Informe ejecutivo",
    "Informes y notificaciones",
    "Reglas automáticas",
    "Destinatarios",
    "Administración",
    "Configuración de IA",
    "Uso y comparativos de IA",
    "Contactos y canales",
)


@pytest.fixture
def context(tmp_path: Path):
    settings = Settings(_env_file=None, storage_dir=tmp_path / "storage")
    settings.ensure_directories()
    engine = create_engine_for_url(settings.database_url)
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    with factory() as session:
        case_id = create_case(session, "Caso de navegación")
        session.commit()
    index = embedded_index(tmp_path)
    document = seed_document(
        factory,
        texts=["Fragmento de prueba para la navegación."],
        index=index,
        embedder=FakeEmbedder(),
        case_id=case_id,
        pages=[2],
    )
    app = create_app(
        settings,
        ollama_probe=lambda: True,
        embedder_factory=lambda: FakeEmbedder(),
        index_factory=lambda: index,
    )
    with TestClient(app) as client:
        yield client, factory, case_id, document
    engine.dispose()


def _aside(html: str) -> str:
    match = re.search(r"<aside[^>]*>(.*?)</aside>", html, re.DOTALL)
    assert match is not None
    return match.group(1)


def _header(html: str) -> str:
    match = re.search(r"<header[^>]*>(.*?)</header>", html, re.DOTALL)
    assert match is not None
    return match.group(1)


def _active_leaf(aside: str) -> tuple[str, str]:
    """Devuelve el ``href`` y el interior del único enlace con ``aria-current``."""
    match = re.search(r'<a\s+href="([^"]+)"\s+aria-current="page"(.*?)</a>', aside, re.DOTALL)
    assert match is not None, "no hay enlace activo en la barra lateral"
    return match.group(1), match.group(2)


def _accordions(fragment: str) -> dict[str, str]:
    """Mapea ``aria-controls`` a ``aria-expanded`` de cada botón de acordeón."""
    states: dict[str, str] = {}
    for tag in re.findall(r"<button[^>]*data-nav-accordion[^>]*>", fragment, re.DOTALL):
        controls = re.search(r'aria-controls="([^"]+)"', tag)
        expanded = re.search(r'aria-expanded="(true|false)"', tag)
        assert controls is not None, tag
        assert expanded is not None, tag
        states[controls.group(1)] = expanded.group(1)
    return states


def _expected_leaves(case_id: str) -> dict[str, tuple[str, str]]:
    return {
        "/cases": ("Listado de casos", "/cases"),
        "/cases/new": ("Nuevo caso", "/cases/new"),
        f"/cases/{case_id}": ("Resumen", f"/cases/{case_id}"),
        f"/cases/{case_id}/documents": ("Documentos", f"/cases/{case_id}/documents"),
        f"/cases/{case_id}/chat": ("Consulta documental", f"/cases/{case_id}/chat"),
        f"/cases/{case_id}/vulnerabilities": (
            "Registros y carga",
            f"/cases/{case_id}/vulnerabilities",
        ),
        f"/cases/{case_id}/reports": ("Informe ejecutivo", f"/cases/{case_id}/reports"),
        f"/cases/{case_id}/notifications": (
            "Informes y notificaciones",
            f"/cases/{case_id}/notifications",
        ),
        f"/cases/{case_id}/notification-rules": (
            "Reglas automáticas",
            f"/cases/{case_id}/notification-rules",
        ),
        "/settings/ai": ("Configuración de IA", "/settings/ai"),
        "/settings/ai/usage": ("Uso y comparativos de IA", "/settings/ai/usage"),
        "/settings/contacts": ("Contactos y canales", "/settings/contacts"),
    }


def test_general_group_and_no_case_options_without_case(context) -> None:
    client, _factory, case_id, _document = context

    page = client.get("/cases")
    html = page.text
    aside = _aside(html)

    assert page.status_code == 200
    assert "Casos" in aside
    assert "Caso actual" not in html
    assert 'href="/cases"' in html and 'href="/cases/new"' in html
    assert 'href="/cases//' not in html
    assert f'href="/cases/{case_id}"' not in aside
    assert "Destinatarios" not in aside
    assert aside.count('aria-current="page"') == 1


def test_case_group_is_visible_and_marks_the_active_section(context) -> None:
    client, _factory, case_id, _document = context

    page = client.get(f"/cases/{case_id}")
    html = page.text
    aside = _aside(html)

    assert "Caso actual" in html
    assert "Caso de navegación" in aside
    assert f'href="/cases/{case_id}"' in aside
    assert f'href="/cases/{case_id}/documents"' in aside
    assert f'href="/cases/{case_id}/chat"' in aside
    assert f'href="/cases/{case_id}/destinations"' in aside
    assert aside.count('aria-current="page"') == 1
    summary_link = re.search(rf'<a\s+href="/cases/{case_id}"\s+aria-current="page"', aside)
    assert summary_link is not None
    assert "<h1" in html and "Resumen" in html


def test_each_section_is_directly_addressable_and_keeps_its_place(context) -> None:
    client, _factory, case_id, _document = context

    expected = {
        f"/cases/{case_id}": "Resumen",
        f"/cases/{case_id}/documents": "Documentos",
        f"/cases/{case_id}/chat": "Consulta documental",
        "/cases/new": "Nuevo caso",
        "/cases": "Casos",
    }
    for url, title in expected.items():
        page = client.get(url)
        assert page.status_code == 200, url
        assert (
            f'<h1 class="mt-3 text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>'
            in page.text
        ), url
        aside = _aside(page.text)
        assert aside.count('aria-current="page"') == 1, url


def test_sidebar_shows_the_full_tree_in_order(context) -> None:
    client, _factory, case_id, _document = context

    aside = _aside(client.get(f"/cases/{case_id}").text)

    positions = [aside.find(label) for label in SIDEBAR_ORDER]
    assert all(position >= 0 for position in positions), positions
    assert positions == sorted(positions)
    assert aside.find("Administración") > aside.find("Destinatarios")
    assert aside.find("Administración") < aside.find("Configuración de IA")


def test_each_route_marks_exactly_one_nav_leaf(context) -> None:
    client, _factory, case_id, _document = context

    for url, (label, leaf_href) in _expected_leaves(case_id).items():
        page = client.get(url)
        assert page.status_code == 200, url
        aside = _aside(page.text)
        assert aside.count('aria-current="page"') == 1, url
        href, inner = _active_leaf(aside)
        assert href == leaf_href, url
        assert label in inner, url


def test_notification_preparation_page_belongs_to_notifications(tmp_path: Path) -> None:
    report_context = build_report_context(tmp_path / "reports")
    with report_context.session_factory() as session:
        created = create_report_version(
            session,
            report_context.settings,
            case_id=report_context.case_id,
            snapshot_id=report_context.snapshot_id,
            author="Prueba",
            chart_renderer=lambda _settings, charts: {key: f"<svg>{key}</svg>" for key in charts},
            pdf_renderer=lambda _settings, _html, _path: b"%PDF-1.4\n%%EOF\n",
        )
        session.commit()
    case_id = report_context.case_id
    url = (
        f"/cases/{case_id}/reports/{created.report_id}"
        f"/versions/{created.version_number}/notifications"
    )

    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        page = client.get(url)

    assert page.status_code == 200, url
    aside = _aside(page.text)
    assert aside.count('aria-current="page"') == 1
    href, inner = _active_leaf(aside)
    assert href == f"/cases/{case_id}/notifications"
    assert "Informes y notificaciones" in inner
    assert "Informe ejecutivo" not in inner


def test_ancestors_expand_for_a_direct_visit(context) -> None:
    client, _factory, case_id, _document = context

    aside = _aside(client.get(f"/cases/{case_id}/notification-rules").text)
    states = _accordions(aside)

    assert states["nav-group-case"] == "true"
    assert states["nav-group-vulnerabilities"] == "true"
    assert states["nav-group-cases"] == "false"
    assert states["nav-group-administration"] == "false"
    # El servidor no oculta paneles: sin JavaScript todas las opciones son alcanzables.
    for panel in re.findall(r'<ul[^>]*id="nav-group-[^"]*"[^>]*>', aside):
        assert "hidden" not in panel


def test_settings_routes_expand_the_administration_group(context) -> None:
    client, _factory, _case_id, _document = context

    aside = _aside(client.get("/settings/contacts").text)
    states = _accordions(aside)

    assert states["nav-group-administration"] == "true"
    assert states["nav-group-cases"] == "false"


def test_accordion_controls_point_to_existing_panels(context) -> None:
    client, _factory, case_id, _document = context

    html = client.get(f"/cases/{case_id}").text
    aside = _aside(html)
    states = _accordions(aside)

    assert set(states) == {
        "nav-group-cases",
        "nav-group-case",
        "nav-group-vulnerabilities",
        "nav-group-administration",
    }
    for controls in states:
        assert f'id="{controls}"' in html
    # La barra lateral y el cajón móvil comparten macro: los identificadores no se repiten.
    ids = re.findall(r'id="((?:nav|mobile-nav)-group-[^"]+)"', html)
    assert len(ids) == len(set(ids))
    assert html.count("data-nav-accordion") == 2 * len(states)
    assert _accordions(html)["mobile-nav-group-case"] == "true"


def test_mobile_drawer_and_landmarks_are_preserved(context) -> None:
    client, _factory, case_id, _document = context

    html = client.get(f"/cases/{case_id}").text

    assert 'aria-label="Navegación principal"' in _aside(html)
    # La barra lateral y el cajón móvil declaran el mismo punto de referencia.
    assert html.count('aria-label="Navegación principal"') == 2
    assert 'id="nav-toggle"' in html
    assert 'aria-controls="mobile-nav"' in html
    assert 'id="mobile-nav"' in html
    assert "data-drawer-close" in html
    assert 'aria-label="Cerrar menú"' in html
    assert 'aria-controls="mobile-nav-group-case"' in html


def test_menu_does_not_list_every_case(context) -> None:
    client, factory, case_id, _document = context
    with factory() as session:
        other_id = create_case(session, "Otro caso del listado")
        session.commit()

    aside = _aside(client.get(f"/cases/{case_id}").text)

    assert "Otro caso del listado" not in aside
    assert other_id not in aside


def test_header_does_not_repeat_the_educational_badge(context) -> None:
    client, _factory, _case_id, _document = context

    html = client.get("/cases").text

    assert "Escenario educativo" not in _header(html)


def test_summary_does_not_render_other_sections(context) -> None:
    client, _factory, case_id, _document = context

    html = client.get(f"/cases/{case_id}").text

    assert 'id="documents-panel"' not in html
    assert 'id="chat-panel"' not in html
    assert "Activos relevantes" in html


def test_documents_fragment_does_not_render_the_shell(context) -> None:
    client, _factory, case_id, _document = context

    page = client.get(f"/cases/{case_id}/documents", headers={"HX-Request": "true"})

    assert page.status_code == 200
    assert page.text.lstrip().startswith('<section id="documents-panel"')
    assert "<aside" not in page.text
    assert "<header" not in page.text


def test_breadcrumbs_follow_the_case(context) -> None:
    client, _factory, case_id, _document = context

    html = client.get(f"/cases/{case_id}/chat").text

    assert "Ruta de navegación" in html
    assert "Casos" in html
    assert "Caso de navegación" in html
    assert "Consulta documental" in html


def test_document_and_fragment_keep_the_case_and_section(context) -> None:
    client, _factory, case_id, document = context

    detail = client.get(f"/cases/{case_id}/documents/{document.document_id}")
    fragment = client.get(
        f"/cases/{case_id}/documents/{document.document_id}"
        f"/versions/{document.version_id}/fragments/{document.chunk_ids[0]}"
    )

    for page in (detail, fragment):
        assert page.status_code == 200
        assert "Caso de navegación" in page.text
        aside = _aside(page.text)
        assert aside.count('aria-current="page"') == 1
        assert 'aria-current="page"' in aside
        assert "Documentos" in aside
    assert "Volver a documentos" in detail.text


def test_fragment_back_link_is_built_by_the_server(context) -> None:
    client, _factory, case_id, document = context
    base = (
        f"/cases/{case_id}/documents/{document.document_id}"
        f"/versions/{document.version_id}/fragments/{document.chunk_ids[0]}"
    )

    with_origin = client.get(base, params={"from": "consultation"})
    without_origin = client.get(base)
    hostile = client.get(base, params={"from": "https://example.test/steal"})

    assert f'href="/cases/{case_id}/chat"' in with_origin.text
    assert "Volver a la consulta" in with_origin.text
    assert "Volver a la consulta" not in without_origin.text
    assert "example.test" not in hostile.text
    assert "Volver a la consulta" not in hostile.text


def test_other_case_resources_stay_hidden(context) -> None:
    client, factory, _case_id, document = context
    with factory() as session:
        other_id = create_case(session, "Otro caso")
        session.commit()

    detail = client.get(f"/cases/{other_id}/documents/{document.document_id}")
    documents = client.get(f"/cases/{other_id}/documents")
    chat = client.get(f"/cases/{other_id}/chat")

    assert detail.status_code == 404
    assert documents.status_code == 200
    assert document.document_id not in documents.text
    assert chat.status_code == 200
    assert "Otro caso" in chat.text


def test_long_case_names_do_not_break_the_sidebar(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, storage_dir=tmp_path / "storage")
    settings.ensure_directories()
    engine = create_engine_for_url(settings.database_url)
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    long_title = ("Caso con un nombre extraordinariamente largo " * 4).strip()
    with factory() as session:
        case_id = create_case(session, long_title)
        session.commit()
    app = create_app(settings, ollama_probe=lambda: True)
    try:
        with TestClient(app) as client:
            html = client.get(f"/cases/{case_id}").text
    finally:
        engine.dispose()

    aside = _aside(html)
    assert "truncate" in aside
    assert f'title="{long_title}"' in aside


def test_pages_use_only_local_resources(context) -> None:
    client, _factory, case_id, _document = context

    for url in (f"/cases/{case_id}", f"/cases/{case_id}/chat", "/cases"):
        html = client.get(url).text
        assert "http://" not in html
        assert "https://" not in html
        assert "/static/css/app.css" in html
        assert "/static/js/navigation.js" in html
        assert "/static/js/forms.js" in html


def test_public_corpus_citation_fragment_opens(context) -> None:
    client, factory, case_id, _document = context
    public = seed_document(
        factory,
        texts=["Guía pública de prueba para citas."],
        source_id="csf2",
        pages=[4],
    )

    page = client.get(
        f"/cases/{case_id}/documents/{public.document_id}"
        f"/versions/{public.version_id}/fragments/{public.chunk_ids[0]}",
        params={"from": "consultation"},
    )

    assert page.status_code == 200
    assert "Corpus público" in page.text
    assert "Volver a la consulta" in page.text
    assert 'aria-current="page"' in _aside(page.text)


def test_header_uses_the_approved_decorative_icon(context) -> None:
    client, _factory, _case_id, _document = context

    html = client.get("/cases").text

    assert 'src="/static/icons/secguard-icon.svg"' in html
    assert 'alt=""' in html
    assert 'aria-hidden="true"' in html
    assert 'href="/static/icons/secguard-icon.svg"' in html
    assert 'href="/static/icons/favicon.ico"' in html
    assert 'href="/static/icons/secguard-icon-512.png"' in html
    assert "/static/favicon.svg" not in html


def test_icon_resources_are_served_locally(context) -> None:
    client, _factory, _case_id, _document = context

    svg = client.get("/static/icons/secguard-icon.svg")
    ico = client.get("/static/icons/favicon.ico")
    png = client.get("/static/icons/secguard-icon-512.png")

    assert svg.status_code == 200
    assert "image/svg+xml" in svg.headers["content-type"]
    assert "<svg" in svg.text
    assert ico.status_code == 200
    assert png.status_code == 200


def test_fragment_highlights_a_quote_with_normalized_whitespace(context) -> None:
    client, factory, case_id, _document = context
    seeded = seed_document(
        factory,
        texts=["El marco define funciones centrales:\n  gobernar,   identificar y proteger."],
        case_id=case_id,
        pages=[7],
    )
    base = (
        f"/cases/{case_id}/documents/{seeded.document_id}"
        f"/versions/{seeded.version_id}/fragments/{seeded.chunk_ids[0]}"
    )

    highlighted = client.get(base, params={"quote": "centrales: gobernar, identificar"})
    missing = client.get(base, params={"quote": "una frase que no está"})

    assert highlighted.status_code == 200
    assert "<mark" in highlighted.text
    assert "centrales:\n  gobernar,   identificar" in highlighted.text
    assert missing.status_code == 200
    assert "<mark" not in missing.text
