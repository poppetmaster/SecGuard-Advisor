"""Pruebas de contrato de las rutas de «Vulnerabilidades»."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.fixtures.qualys import make_row, write_csv

from secguard_advisor.config import Settings
from secguard_advisor.db.base import Base
from secguard_advisor.db.engine import create_engine_for_url
from secguard_advisor.db.models import QualysImport, QualysVulnerability
from secguard_advisor.web.app import create_app

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "files"
ORIGIN = {"Origin": "http://testserver"}
HTMX = {**ORIGIN, "HX-Request": "true"}


def _settings(tmp_path: Path, **overrides) -> Settings:
    return Settings(_env_file=None, storage_dir=tmp_path / "storage", **overrides)


def _prepare(settings: Settings) -> None:
    settings.ensure_directories()
    engine = create_engine_for_url(settings.database_url)
    Base.metadata.create_all(engine)
    engine.dispose()


@pytest.fixture
def client(tmp_path: Path):
    settings = _settings(tmp_path)
    _prepare(settings)
    app = create_app(settings, ollama_probe=lambda: True)
    with TestClient(app) as test_client:
        yield test_client


def _create_case(client: TestClient, title: str = "Caso vulnerabilidades") -> str:
    response = client.post(
        "/cases",
        data={"title": title},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert response.status_code == 303
    return response.headers["location"].split("/")[-1]


def _upload(client: TestClient, case_id: str, name: str, data: bytes):
    return client.post(
        f"/cases/{case_id}/vulnerabilities/imports/validate",
        files={"file": (name, data, "text/csv")},
        headers=HTMX,
    )


def _follow(client: TestClient, response):
    target = response.headers.get("HX-Redirect")
    assert target, response.text
    return client.get(target)


def _records(client: TestClient, case_id: str) -> list[QualysImport]:
    with client.app.state.session_factory() as session:
        return list(
            session.scalars(
                select(QualysImport)
                .where(QualysImport.case_id == case_id)
                .order_by(QualysImport.created_at)
            )
        )


def test_section_form_and_navigation(client) -> None:
    case_id = _create_case(client)
    section = client.get(f"/cases/{case_id}/vulnerabilities")
    form = client.get(f"/cases/{case_id}/vulnerabilities/imports/new")

    assert section.status_code == 200
    assert "Vulnerabilidades" in section.text
    assert "Sin importaciones confirmadas" in section.text
    assert '<div class="mx-auto w-full max-w-7xl">' in section.text
    assert f"/cases/{case_id}/vulnerabilities/imports/new" in section.text
    assert form.status_code == 200
    assert "Validar archivo" in form.text
    assert 'name="file"' in form.text
    assert 'name="manifest"' not in form.text
    assert 'name="path"' not in form.text


def test_valid_upload_preview_confirm_and_idempotency(client) -> None:
    case_id = _create_case(client)
    content = (FIXTURES / "qualys_synthetic_valid.csv").read_bytes()

    preview_response = _upload(client, case_id, "valid.csv", content)
    assert preview_response.status_code == 200
    preview = _follow(client, preview_response)
    assert "Listo para confirmar" in preview.text
    assert "Confirmar importación" in preview.text
    assert "Synthetic one" in preview.text
    assert ">Instantánea completa</p>" in preview.text
    assert "Información disponible del reporte" in preview.text
    records = _records(client, case_id)
    assert len(records) == 1
    import_id = records[0].id
    assert records[0].status == "staged"

    confirmed = client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )
    assert confirmed.status_code == 200
    confirmed_page = _follow(client, confirmed)
    assert confirmed_page.status_code == 200
    assert "Importación confirmada" in confirmed_page.text
    assert _records(client, case_id)[0].status == "confirmed"

    again = client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )
    assert again.status_code == 200
    assert "/vulnerabilities?notice=idempotent" in again.headers.get("HX-Redirect", "")
    again_page = _follow(client, again)
    assert "ya estaba confirmada" in again_page.text

    section = client.get(f"/cases/{case_id}/vulnerabilities")
    assert section.status_code == 200
    assert "Instantánea confirmada" in section.text
    assert "Synthetic one" in section.text
    assert "Alta" in section.text
    assert "<script>alert" not in section.text


def test_rejected_empty_and_invalid_header_cannot_confirm(client) -> None:
    case_id = _create_case(client)
    invalid_rows_response = _upload(
        client,
        case_id,
        "invalid.csv",
        (FIXTURES / "qualys_synthetic_invalid_rows.csv").read_bytes(),
    )
    invalid_rows = _follow(client, invalid_rows_response)
    assert "Rechazado" in invalid_rows.text
    assert "invalid_severity" in invalid_rows.text
    assert "Confirmar importación" not in invalid_rows.text

    empty_response = _upload(client, case_id, "empty.csv", b"")
    empty = _follow(client, empty_response)
    assert "Rechazado" in empty.text
    assert "El archivo está vacío" in empty.text

    header_response = _upload(
        client,
        case_id,
        "header.csv",
        (FIXTURES / "qualys_synthetic_invalid_header.csv").read_bytes(),
    )
    header = _follow(client, header_response)
    assert "header_mismatch" in header.text

    records = _records(client, case_id)
    assert {record.status for record in records} == {"rejected"}
    with client.app.state.session_factory() as session:
        assert session.scalar(select(QualysVulnerability).limit(1)) is None


def test_oversized_and_invalid_extension(tmp_path: Path) -> None:
    settings = _settings(tmp_path, qualys_max_bytes=20)
    _prepare(settings)
    app = create_app(settings, ollama_probe=lambda: True)
    with TestClient(app) as client:
        case_id = _create_case(client)
        oversized = _upload(
            client,
            case_id,
            "valid.csv",
            (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
        )
        assert oversized.status_code == 413
        assert "supera el tamaño" in oversized.text

        wrong = client.post(
            f"/cases/{case_id}/vulnerabilities/imports/validate",
            files={"file": ("report.txt", b"x", "text/plain")},
            headers=HTMX,
        )
        assert wrong.status_code == 422
        assert "Solo se admite" in wrong.text


def test_cancel_keeps_current_snapshot(client) -> None:
    case_id = _create_case(client)
    first = _upload(
        client,
        case_id,
        "first.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
    )
    assert first.status_code == 200
    first_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{first_id}/confirm",
        headers=HTMX,
    )

    second = _upload(
        client,
        case_id,
        "second.csv",
        (FIXTURES / "qualys_synthetic_second.csv").read_bytes(),
    )
    assert second.status_code == 200
    second_id = next(record.id for record in _records(client, case_id) if record.id != first_id)
    cancelled = client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{second_id}/cancel",
        headers=HTMX,
    )
    assert cancelled.status_code == 200
    cancelled_page = _follow(client, cancelled)
    assert "no cambió" in cancelled_page.text

    section = client.get(f"/cases/{case_id}/vulnerabilities")
    assert "Instantánea confirmada" in section.text
    assert "#1" in section.text
    with client.app.state.session_factory() as session:
        first_record = session.get(QualysImport, first_id)
        second_record = session.get(QualysImport, second_id)
        assert first_record.status == "confirmed"
        assert second_record.status == "cancelled"


def test_case_isolation(client) -> None:
    case_a = _create_case(client, "Caso A")
    case_b = _create_case(client, "Caso B")
    preview = _upload(
        client,
        case_a,
        "a.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
    )
    assert preview.status_code == 200
    import_id = _records(client, case_a)[0].id

    assert client.get(f"/cases/{case_b}/vulnerabilities/imports/{import_id}").status_code == 404
    assert (
        client.post(
            f"/cases/{case_b}/vulnerabilities/imports/{import_id}/confirm",
            headers=HTMX,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/cases/{case_b}/vulnerabilities/imports/{import_id}/cancel",
            headers=HTMX,
        ).status_code
        == 404
    )
    assert import_id not in client.get(f"/cases/{case_b}/vulnerabilities").text


def test_csv_content_is_escaped_and_results_not_rendered(client, tmp_path: Path) -> None:
    case_id = _create_case(client)
    row = make_row(
        QID="930001",
        IP="10.0.9.1",
        FQDN="safe.example",
        Title="<script>alert(1)</script>",
        Results="<script>evil()</script>",
    )
    path = tmp_path / "unsafe.csv"
    content = write_csv(path, [row])
    preview = _follow(client, _upload(client, case_id, "unsafe.csv", content))
    assert preview.status_code == 200
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )
    section = client.get(f"/cases/{case_id}/vulnerabilities")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in section.text
    assert "<script>alert(1)</script>" not in section.text
    assert "evil()" not in section.text


def test_history_selector_persists_selected_snapshot(client) -> None:
    case_id = _create_case(client)
    first = _upload(
        client,
        case_id,
        "first.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
    )
    assert first.status_code == 200
    first_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{first_id}/confirm",
        headers=HTMX,
    )
    second = _upload(
        client,
        case_id,
        "second.csv",
        (FIXTURES / "qualys_synthetic_second.csv").read_bytes(),
    )
    assert second.status_code == 200
    second_id = next(record.id for record in _records(client, case_id) if record.id != first_id)
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{second_id}/confirm",
        headers=HTMX,
    )

    default = client.get(f"/cases/{case_id}/vulnerabilities")
    assert default.status_code == 200
    assert "Synthetic new" in default.text
    assert "Synthetic one" not in default.text
    assert f'value="{second_id}" selected' in default.text

    selected = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": first_id},
    )
    assert selected.status_code == 200
    assert "Synthetic one" in selected.text
    assert "Histórica" in selected.text
    assert "5 válidos · 0 inválidos" in selected.text
    assert f'value="{first_id}" selected' in selected.text

    reloaded = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": first_id},
    )
    assert reloaded.status_code == 200
    assert f'value="{first_id}" selected' in reloaded.text
    assert "Synthetic one" in reloaded.text

    history = client.get(f"/cases/{case_id}/vulnerabilities/imports")
    assert history.status_code == 200
    assert "Consultar" in history.text
    assert first_id in history.text and second_id in history.text
    assert "La última instantánea confirmada es la predeterminada" in history.text

    with client.app.state.session_factory() as session:
        staged = QualysImport(
            id="a" * 32,
            case_id=case_id,
            status="staged",
            original_filename="staged.csv",
            csv_sha256="b" * 64,
            csv_bytes=1,
            manifest_status="absent",
            row_count=1,
            valid_rows=1,
            invalid_rows=0,
            warning_rows=0,
            manual_review_rows=0,
            possible_repeat_groups=0,
            possible_repeat_rows=0,
            status_counts_json="{}",
            severity_counts_json="{}",
            exploitability_counts_json="{}",
            malware_counts_json="{}",
            priority_counts_json="{}",
            summary_json="{}",
            adapter_version="test",
            severity_policy_version="test",
            status_policy_version="test",
            priority_rule_version="test",
            created_at="2026-11-09T00:00:00+00:00",
            expires_at="2026-11-10T00:00:00+00:00",
        )
        session.add(staged)
        session.commit()
    assert (
        client.get(f"/cases/{case_id}/vulnerabilities", params={"import_id": "a" * 32}).status_code
        == 404
    )


def test_filters_keep_snapshot_and_filtered_counts(client) -> None:
    case_id = _create_case(client)
    preview = _upload(
        client,
        case_id,
        "valid.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
    )
    assert preview.status_code == 200
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )

    fixed = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "status_group": "fixed"},
    )
    assert fixed.status_code == 200
    assert "Synthetic four" in fixed.text
    assert "Synthetic one" not in fixed.text
    assert "Estado: Fixed" in fixed.text
    assert f'name="import_id" value="{import_id}"' in fixed.text
    assert "1 válidos · 0 inválidos" in fixed.text

    severity = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "severity_level": "2"},
    )
    assert severity.status_code == 200
    assert "Synthetic four" in severity.text
    assert "Synthetic one" not in severity.text
    assert "Severidad: Baja" in severity.text

    priority = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "priority": "true"},
    )
    assert priority.status_code == 200
    assert "Synthetic one" in priority.text and "Synthetic two" in priority.text
    assert "Synthetic three" not in priority.text
    assert "Ambos indicadores positivos" in priority.text
    assert 'data-metric-card="both-positive" data-metric-value="2"' in priority.text

    indicators = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={
            "import_id": import_id,
            "status_group": "all",
            "exploitability": "positive",
        },
    )
    assert indicators.status_code == 200
    assert "Synthetic three" in indicators.text
    assert "Synthetic four" not in indicators.text

    malware_negative = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "status_group": "all", "malware": "negative_no_info"},
    )
    assert malware_negative.status_code == 200
    assert "Synthetic four" in malware_negative.text
    assert "Synthetic one" not in malware_negative.text

    no_match = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "asset": "activo-inexistente"},
    )
    assert no_match.status_code == 200
    assert "Sin registros para estos filtros" in no_match.text
    assert "Sin importaciones confirmadas" not in no_match.text

    invalid = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "severity_level": "9"},
    )
    assert invalid.status_code == 200
    assert "La severidad debe estar entre 1 y 5" in invalid.text


def test_fixed_with_both_indicators_is_shown_as_antecedent(client) -> None:
    case_id = _create_case(client)
    preview = _upload(
        client,
        case_id,
        "mixed.csv",
        (FIXTURES / "qualys_synthetic_mixed.csv").read_bytes(),
    )
    assert preview.status_code == 200
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )

    fixed = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "status_group": "fixed"},
    )
    assert fixed.status_code == 200
    assert "Synthetic fixed" in fixed.text
    assert "Explotabilidad positiva y malware positivo" in fixed.text
    assert "Antecedente prioritario; no es remediación pendiente." in fixed.text


def test_clarify_panel_explains_categories_and_scope(client) -> None:
    case_id = _create_case(client)
    _upload(
        client,
        case_id,
        "valid.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
    )
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )

    page = client.get(f"/cases/{case_id}/vulnerabilities")
    assert page.status_code == 200
    assert "Información disponible del reporte" in page.text
    assert (
        "Un campo vacío no confirma ni descarta explotabilidad o malware. "
        "Puedes continuar con el análisis y generar el informe."
    ) in page.text
    assert "Alcance: instantánea completa" in page.text
    assert "¿Qué puedo hacer?" in page.text
    assert "Revisar los registros filtrados" in page.text
    assert "no consulta Qualys" in page.text
    assert "pueden coincidir" in page.text
    assert "no se obtiene sumándolas" in page.text
    assert 'data-clarify="unknown_status">1 con estado desconocido' in page.text
    assert 'data-clarify="not_provided">' in page.text
    assert 'data-clarify="unrecognized">' in page.text
    assert 'data-clarify="total">3 registros afectados en total' in page.text
    assert "UnknownState" in page.text
    assert 'href="?status_group=manual_review' not in page.text
    assert "status_group=manual_review" in page.text
    assert "reason=not_provided" in page.text
    assert "reason=unrecognized" in page.text


def test_clarify_total_counts_a_record_with_three_reasons_once(client, tmp_path: Path) -> None:
    case_id = _create_case(client)
    row = make_row(
        QID="930010",
        IP="10.0.9.10",
        FQDN="double.example",
        DNS="double.example",
        Title="Double counted",
        **{"Vuln Status": "UnknownState"},
    )
    content = write_csv(tmp_path / "double.csv", [row])
    preview = _upload(client, case_id, "double.csv", content)
    assert preview.status_code == 200
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )

    page = client.get(f"/cases/{case_id}/vulnerabilities", params={"import_id": import_id})
    assert page.status_code == 200
    assert 'data-clarify="unknown_status">1 con estado desconocido' in page.text
    assert 'data-clarify="not_provided">1 con datos no proporcionados' in page.text
    assert 'data-clarify="total">1 registros afectados en total' in page.text
    assert 'data-clarify="total">3 registros afectados en total' not in page.text


def test_manual_review_filter_keeps_indicator_filters_independent(client) -> None:
    case_id = _create_case(client)
    _upload(
        client,
        case_id,
        "valid.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
    )
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )

    manual = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "status_group": "manual_review"},
    )
    assert manual.status_code == 200
    assert 'data-clarify="unknown_status">1 con estado desconocido' in manual.text
    assert 'data-clarify="total">1 registros afectados en total' in manual.text

    indeterminate = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "status_group": "all", "exploitability": "indeterminate"},
    )
    assert indeterminate.status_code == 200
    assert "Synthetic four" in indeterminate.text and "Synthetic five" in indeterminate.text
    assert 'data-clarify="unknown_status">1 con estado desconocido' in indeterminate.text
    assert 'data-clarify="total">2 registros afectados en total' in indeterminate.text
    assert "Alcance: filtros activos" in indeterminate.text


def test_cards_state_their_scope(client) -> None:
    case_id = _create_case(client)
    _upload(
        client,
        case_id,
        "valid.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
    )
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )

    complete = client.get(f"/cases/{case_id}/vulnerabilities", params={"import_id": import_id})
    assert complete.status_code == 200
    assert ">Instantánea completa</p>" in complete.text
    assert ">Filtros activos</p>" not in complete.text
    assert 'data-metric-card="total" data-metric-value="5"' in complete.text

    filtered = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "status_group": "fixed"},
    )
    assert filtered.status_code == 200
    assert ">Filtros activos</p>" in filtered.text
    assert ">Instantánea completa</p>" not in filtered.text
    assert "Instantánea completa, sin filtros aplicados" in filtered.text
    assert 'data-metric-card="total" data-metric-value="1"' in filtered.text


def test_indicator_cards_always_show_three_states(client) -> None:
    case_id = _create_case(client)
    _upload(
        client,
        case_id,
        "valid.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
    )
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )

    page = client.get(f"/cases/{case_id}/vulnerabilities", params={"import_id": import_id})
    assert page.status_code == 200
    assert "Positivo" in page.text
    assert "Negativo/no informado" in page.text
    assert "Indeterminado" in page.text
    assert 'data-metric-key="positive" data-metric-count="3"' in page.text
    assert 'data-metric-key="positive" data-metric-count="2"' in page.text
    assert 'data-metric-key="indeterminate" data-metric-count="2"' in page.text
    assert 'data-metric-key="negative_no_info" data-metric-count="0"' in page.text
    assert 'data-metric-key="negative_no_info" data-metric-count="1"' in page.text


def test_metric_card_is_shared_with_the_executive_report() -> None:
    templates = Path(__file__).resolve().parents[2] / "src" / "secguard_advisor" / "web"
    component = (templates / "templates" / "components" / "metric_card.html").read_text(
        encoding="utf-8"
    )
    assert "{% macro metric_card(" in component
    report_cards = (templates / "templates" / "reports" / "_cards.html").read_text(encoding="utf-8")
    assert '{% from "components/metric_card.html" import metric_card %}' in report_cards
    vulnerability_cards = (templates / "templates" / "vulnerabilities" / "_summary.html").read_text(
        encoding="utf-8"
    )
    assert '{% from "components/metric_card.html" import metric_card %}' in vulnerability_cards


def test_reason_filter_separates_not_provided_from_unrecognized(client, tmp_path: Path) -> None:
    case_id = _create_case(client)
    empty = make_row(
        QID="940001",
        FQDN="vacio.example",
        DNS="vacio.example",
        Title="Sin informacion",
        Exploitability="",
        **{"Associated Malware": ""},
    )
    structured = make_row(
        QID="940002",
        FQDN="raro.example",
        DNS="raro.example",
        Title="Estructura rara",
        Exploitability="texto libre sin etiquetas",
        **{"Associated Malware": "otro texto sin etiquetas"},
    )
    plain = make_row(
        QID="940003",
        FQDN="plano.example",
        DNS="plano.example",
        Title="Sin marcadores",
        Exploitability="None",
        **{"Associated Malware": "None"},
    )
    content = write_csv(tmp_path / "reasons.csv", [empty, structured, plain])
    assert _upload(client, case_id, "reasons.csv", content).status_code == 200
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )

    page = client.get(f"/cases/{case_id}/vulnerabilities", params={"import_id": import_id})
    assert 'data-clarify="not_provided">1 con datos no proporcionados' in page.text
    assert 'data-clarify="unrecognized">1 con valores no reconocidos' in page.text
    assert "reason=not_provided" in page.text
    assert "reason=unrecognized" in page.text
    assert f"import_id={import_id}" in page.text

    not_provided = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "reason": "not_provided"},
    )
    assert not_provided.status_code == 200
    assert "Sin informacion" in not_provided.text
    assert "Estructura rara" not in not_provided.text
    assert "Información: Datos no proporcionados" in not_provided.text
    dash = "\N{EN DASH}"
    assert f"Mostrando filas 1{dash}1 de 1" in not_provided.text
    assert 'data-clarify="not_provided">1 con datos no proporcionados' in not_provided.text

    unrecognized = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "reason": "unrecognized"},
    )
    assert unrecognized.status_code == 200
    assert "Estructura rara" in unrecognized.text
    assert "Sin informacion" not in unrecognized.text
    assert "Información: Valores no reconocidos" in unrecognized.text
    assert 'data-clarify="unrecognized">1 con valores no reconocidos' in unrecognized.text

    invalid = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "reason": "inventado"},
    )
    assert invalid.status_code == 200
    assert "El motivo de información no es válido." in invalid.text
    assert "Estructura rara" in invalid.text and "Sin informacion" in invalid.text


def test_clarify_links_keep_snapshot_and_active_filters(client, tmp_path: Path) -> None:
    case_id = _create_case(client)
    content = write_csv(
        tmp_path / "scope.csv",
        [
            make_row(
                QID="940010",
                FQDN="scope.example",
                DNS="scope.example",
                Title="Scope row",
                Severity="5",
                Exploitability="",
                **{"Associated Malware": ""},
            )
        ],
    )
    assert _upload(client, case_id, "scope.csv", content).status_code == 200
    import_id = _records(client, case_id)[0].id
    client.post(
        f"/cases/{case_id}/vulnerabilities/imports/{import_id}/confirm",
        headers=HTMX,
    )

    page = client.get(
        f"/cases/{case_id}/vulnerabilities",
        params={"import_id": import_id, "severity_level": "5"},
    )
    assert page.status_code == 200
    assert "Alcance: filtros activos" in page.text
    assert "severity_level=5" in page.text
    assert f"import_id={import_id}" in page.text
    assert "reason=not_provided" in page.text
    assert "status_group=manual_review" in page.text
