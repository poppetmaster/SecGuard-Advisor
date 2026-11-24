"""Automatic synthesis policy: factual only never spends AI; AI needs authorization."""

from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy import select
from tests.fixtures.notifications import (
    fake_charts,
    fake_pdf,
    make_eligible_contact,
    make_rule,
    stage_and_confirm,
)

from secguard_advisor.cases.external import ExternalProcessingBlocked
from secguard_advisor.db.models import ReportVersion, Run
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.executor import run_pending_evaluations


def _forbidden_generator(*_args, **_kwargs):
    raise AssertionError("El proveedor de IA no debe llamarse en esta prueba")


def _run(report_context, *, synthesis_generator=None) -> None:
    run_pending_evaluations(
        report_context.session_factory,
        report_context.settings,
        StubTelegramTransport(),
        chart_renderer=fake_charts,
        pdf_renderer=fake_pdf,
        synthesis_generator=synthesis_generator,
    )


def test_factual_only_does_not_call_ai(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], synthesis_policy="factual_only", activate=True)
    stage_and_confirm(report_context)

    _run(report_context, synthesis_generator=_forbidden_generator)

    with report_context.session_factory() as session:
        version = session.scalar(select(ReportVersion))
        assert version.synthesis_status == "not_requested"
        assert version.ai_run_id is None
        assert session.query(Run).count() == 0


def test_ai_if_budget_without_authorization_does_not_call_ai(report_context, monkeypatch) -> None:
    from secguard_advisor.reports import synthesis as synthesis_module

    monkeypatch.setattr(
        synthesis_module,
        "resolve_turn_settings",
        lambda _session, _settings: SimpleNamespace(generation_provider="deepseek"),
    )

    def _blocked(*_args, **_kwargs):
        raise ExternalProcessingBlocked("Sin autorización externa.")

    monkeypatch.setattr(synthesis_module, "ensure_external_allowed", _blocked)
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], synthesis_policy="ai_if_budget", activate=True)
    stage_and_confirm(report_context)

    _run(report_context, synthesis_generator=_forbidden_generator)

    with report_context.session_factory() as session:
        version = session.scalar(select(ReportVersion))
        assert version.synthesis_status == "unavailable"
        assert version.ai_run_id is None
        assert session.query(Run).count() == 0
