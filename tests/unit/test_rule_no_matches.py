"""A rule without matching records is skipped before generation or delivery."""

from __future__ import annotations

from sqlalchemy import select
from tests.fixtures.notifications import (
    fake_charts,
    fake_pdf,
    make_eligible_contact,
    make_rule,
    stage_and_confirm,
)

from secguard_advisor.db.models import (
    NotificationEvent,
    NotificationRuleEvaluation,
    QualysImport,
    ReportVersion,
)
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.executor import run_pending_evaluations
from secguard_advisor.reports.metrics import ReportFilters, matching_records


def _run(report_context, transport: StubTelegramTransport) -> list[str]:
    return run_pending_evaluations(
        report_context.session_factory,
        report_context.settings,
        transport,
        case_id=report_context.case_id,
        chart_renderer=fake_charts,
        pdf_renderer=fake_pdf,
    )


def test_rule_without_matching_records_is_skipped(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], filters={"qid": "999999999"}, activate=True)
    import_id = stage_and_confirm(report_context)
    transport = StubTelegramTransport()

    assert _run(report_context, transport) == ["skipped"]

    assert transport.calls == []
    with report_context.session_factory() as session:
        record = session.get(QualysImport, import_id)
        assert (
            matching_records(
                session,
                case_id=report_context.case_id,
                snapshot=record,
                filters=ReportFilters(qid="999999999"),
            )
            == 0
        )
        assert session.query(ReportVersion).count() == 0
        assert session.query(NotificationEvent).count() == 0
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "skipped"
        assert evaluation.reason_code == "no_matching_records"
        assert evaluation.report_version_id is None


def test_matching_rule_delivers_normally(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], filters={"qid": "900001"}, activate=True)
    import_id = stage_and_confirm(report_context)
    transport = StubTelegramTransport()

    assert _run(report_context, transport) == ["done"]

    assert sum(1 for call in transport.calls if call.method == "send_message") == 1
    assert sum(1 for call in transport.calls if call.method == "send_document") == 1
    with report_context.session_factory() as session:
        record = session.get(QualysImport, import_id)
        assert (
            matching_records(
                session,
                case_id=report_context.case_id,
                snapshot=record,
                filters=ReportFilters(qid="900001"),
            )
            == 2  # dos filas; un CVE múltiple no multiplica el conteo
        )
        assert session.query(ReportVersion).count() == 1
        assert session.query(NotificationEvent).count() == 1
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "done"
        assert evaluation.reason_code is None
